"""Which kind of mod a pak is - asked of the converters themselves, so tool and converter agree."""
import os
from dataclasses import dataclass
from altui_tool import converters  # noqa: F401  (puts the converters on sys.path)
import bodypak, bodyscale_groups, idlepak, idle_mods, weaponpak, weapon_skins
try:   # walk / run mods: only with converters from an AltUI that has them (scripts/sync_converters.sh)
    import walkpak, walk_mods
    WALK = True
except ImportError:
    WALK = False
try:   # own skins of body chips (bodypak --skins): only with converters that have them
    import bodyskins
    SKINS = True
except ImportError:
    SKINS = False
from pakio import open_pak
from altui_tool.i18n import tr

KINDS = ("body", "weapon", "idle") + (("walk",) if WALK else ())
# what a converted pak's folder starts with, as the converters (and AltUI's scan) name them
CONVERTED = (("body", bodyscale_groups.MOD_PREFIXES), ("weapon", weapon_skins.MOD_PREFIXES), ("idle", (idle_mods.MOD_PREFIX,))) + ((("walk", (walk_mods.MOD_PREFIX,)),) if WALK else ())


@dataclass
class Detection:
    kind: str                       # "body" | "weapon" | "idle" | "walk" | "unknown"
    weapon: str | None = None       # weapon mods: the weapon, when the pak tells
    parts: tuple = ()               # weapon mods: of "skin", "model", "sound"
    message: str = ""               # shown under the form
    blocking: bool = False          # the converter would refuse this pak as the detected kind
    needs_game_pak: bool = False    # a shot sound that is the wave behind the game's cue: the converter needs pakchunk0


def detect(path):
    pk = None
    try:
        pk = open_pak(path)
        return _detect(pk)
    except Exception:
        return Detection("unknown", message=tr("detect.unreadable"), blocking=True)
    finally:
        if pk is not None:
            pk.f.close()      # an open handle would keep Windows from deleting or overwriting the file


def converted(paths):
    """The kind when the pak is already an AltUI mod: everything in one /Game/Mod/<prefix><name>/ folder."""
    folders = {p.split("/")[3] if p.startswith("/Game/Mod/") and p.count("/") > 3 else None for p in paths}
    if len(folders) != 1 or None in folders:
        return None
    folder = folders.pop()
    return next((kind for kind, prefixes in CONVERTED if folder.startswith(prefixes)), None)


def _detect(pk):
    paths = sorted(p for p in (bodypak.pkg_path(pk, k) for k in pk.files) if p)
    done = converted(paths)
    if done:
        return Detection(done, message=tr("detect.converted", kind=tr("kind." + done)), blocking=True)
    try:
        bodypak.find_mesh(pk)
        return Detection("body")
    except SystemExit:
        pass
    if idle_mods.GAME_IDLE.lower() in {p.lower() for p in paths}:
        try:
            idlepak.find_idle(pk)
            return Detection("idle")
        except SystemExit as e:
            return Detection("idle", message=str(e), blocking=True)
    if WALK and {walk_mods.GAME_WALK.lower(), walk_mods.GAME_RUN.lower()} & {p.lower() for p in paths}:
        try:
            walkpak.find_anims(pk)
            return Detection("walk")
        except SystemExit as e:
            return Detection("walk", message=str(e), blocking=True)
    try:
        tex, meshes, weapon, _icon, sounds, _paints = weaponpak.collect(pk, None)
    except SystemExit as e:
        weaponish = any(weaponpak.weapon_rel(pk, k) for k in pk.files) or any(weapon_skins.shot_targets(p) for p in paths)
        if not weaponish:
            return Detection("unknown", message=tr("detect.unknown", paths=", ".join(paths[:5]) or "-"))
        if str(e).startswith("cannot tell which weapon"):
            return Detection("weapon", message=tr("detect.pick_weapon"))
        return Detection("weapon", message=str(e), blocking=True)
    parts = tuple(n for n, on in (("skin", tex), ("model", meshes), ("sound", sounds)) if on)
    return Detection("weapon", weapon=weapon, parts=parts, needs_game_pak="wave" in sounds.values())


def drop_roles(paths):
    """Several paks dropped at once: exactly one body pak plus paks that bring skin textures and no body -> (body, [skin paks]),
    for one bodypak call with --skins. ValueError with the message to show otherwise (also when the converters lack --skins)."""
    if not SKINS:
        raise ValueError(tr("drop.one_only"))
    bodies, skins, other = [], [], []
    for p in paths:
        pk = None
        try:
            pk = open_pak(p)
            try:
                bodypak.find_mesh(pk); bodies.append(p)
            except SystemExit:
                (skins if bodyskins.skin_files(pk) else other).append(p)
        except (Exception, SystemExit):
            other.append(p)
        finally:
            if pk is not None:
                pk.f.close()   # Windows: an open handle keeps the file from being replaced or deleted
    if len(bodies) > 1:
        raise ValueError(tr("drop.two_bodies", names=", ".join(os.path.basename(b) for b in bodies)))
    if other:
        raise ValueError(tr("drop.not_skins", names=", ".join(os.path.basename(o) for o in other)))
    if not bodies:
        raise ValueError(tr("drop.no_body"))
    return bodies[0], skins
