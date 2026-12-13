"""Shared export logic for campaign data (quests, quest items, NPCs, bosses, monsters).

PoE1 and PoE2 store the same information in tables whose column names differ slightly, so
columns are looked up by a list of candidate names.
"""

import re
from typing import Any, Iterable, Optional

from PyPoE.poe.file.dat import DatRecord, RelationalReader

ACT_IN_PATH = re.compile(r"Act_?(\d+)", re.IGNORECASE)


def col(row: DatRecord, *names: str, default: Any = None) -> Any:
    """Value of the first column of `row` that exists among `names`."""
    keys = row.keys()
    for name in names:
        if name in keys:
            return row[name]
    return default


def key_id(value: Optional[DatRecord], field: str = "Id") -> Optional[str]:
    if value is None:
        return None
    return value[field] if field in value.keys() else None


def ids(values: Optional[Iterable[DatRecord]], field: str = "Id") -> list:
    return [key_id(v, field) for v in values or [] if v is not None]


def client_string(value: Optional[DatRecord]) -> Optional[str]:
    """Text of a ClientStrings row (None when unset or empty)."""
    if value is None:
        return None
    text = col(value, "Text")
    return text or None


def table(rr: RelationalReader, name: str) -> list:
    return rr[name + ".dat64"].table_data


def quests(rr: RelationalReader) -> dict:
    """Quests with their journal states, item rewards and static rewards."""
    result: dict = {}
    for q in table(rr, "Quest"):
        result[q["Id"]] = {
            "name": q["Name"],
            "act": q["Act"],
            "type": key_id(q["Type"]),
            "icon": q["Icon_DDSFile"] or None,
            "areas": ids(col(q, "WorldAreas", default=[])),
            "states": [],
            "rewards": [],
            "static_rewards": [],
        }

    for s in table(rr, "QuestStates"):
        quest = result.get(key_id(s["Quest"]))
        if quest is None:
            continue
        text, message = s["Text"], s["Message"]
        if not text and not message:
            continue
        pins = col(s, "MapPinsKeys1", "MapPinsKeys", default=[])
        quest["states"].append(
            {
                "order": s["Order"],
                "text": text or None,
                "message": message or None,
                "map_pins": ids(pins),
                "areas": ids(col(s, "Area", "WorldArea", default=[])),
                "flags_present": ids(s["FlagsPresent"]),
                "flags_missing": ids(s["FlagsMissing"]),
            }
        )

    offers = {o["Id"]: key_id(o["QuestKey"]) for o in table(rr, "QuestRewardOffers")}
    for r in table(rr, "QuestRewards"):
        offer = r["RewardOffer"]
        quest = result.get(offers.get(key_id(offer)) if offer is not None else None)
        item = r["Reward"]
        if quest is None or item is None:
            continue
        rarity = col(r, "RewardRarity")
        quest["rewards"].append(
            {
                "offer": key_id(offer),
                "item": item["Id"],
                "name": item["Name"],
                "level": r["RewardLevel"],
                "stack": r["RewardStack"],
                "rarity": key_id(rarity) if rarity is not None else None,
                "classes": ids(r["Characters"], "Name"),
            }
        )

    for r in table(rr, "QuestStaticRewards"):
        quest = result.get(key_id(r["QuestKey"]))
        if quest is None:
            continue
        stats = col(r, "StatsKeys", "RewardStats", default=[])
        values = col(r, "StatValues", "RewardStatsValues", default=[])
        quest["static_rewards"].append(
            {
                "flag": key_id(r["QuestFlag"]),
                "stats": {key_id(s): v for s, v in zip(stats, values) if s is not None},
                "message": client_string(col(r, "ClientStringsKey", "CompletionNotification", "Message")),
            }
        )
    for quest in result.values():
        quest["states"].sort(key=lambda s: s["order"])
    return result


def quest_items(rr: RelationalReader) -> dict:
    """Quest items, keyed by base item id."""
    result: dict = {}
    for q in table(rr, "QuestItems"):
        item = col(q, "BaseItemType", "Item")
        if item is None:
            continue
        result[item["Id"]] = {
            "name": item["Name"],
            "description": client_string(q["Description"]),
            "help_text": client_string(q["HelpText"]),
            "quest_flag": key_id(q["TriggeredQuestFlag"]),
        }
    return result


PORTRAIT_HEIGHT = 256


def npc_portraits(rr: RelationalReader, file_system, data_path: Optional[str]) -> dict:
    """Dialogue portraits by NPC name, exported as `npc_portraits/<name>.webp` (256 px high).

    Exported even with REPOE_NO_IMAGES (set REPOE_NO_PORTRAITS to skip them).
    Returns {portrait name: relative image path}.
    """
    import os

    from RePoE.parser.util import export_image

    if file_system is None or data_path is None or os.environ.get("REPOE_NO_PORTRAITS"):
        return {}

    def shrink(image):
        if image.height > PORTRAIT_HEIGHT:
            width = round(image.width * PORTRAIT_HEIGHT / image.height)
            image = image.resize((width, PORTRAIT_HEIGHT))
        return image

    result: dict = {}
    for p in table(rr, "NPCPortraits"):
        name, path = p["Name"], p["PortraitFile"]
        if not name or not path:
            continue
        slug = re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")
        out = f"npc_portraits/{slug}.dds"
        dds = f"Art/Textures/Interface/2D/{path.removeprefix('Art/')}.dds"
        if export_image(dds, data_path, file_system, out, [".webp"], shrink, always=True):
            image = f"npc_portraits/{slug}.webp"
            # retrouvé par le nom du portrait ou par celui de son fichier (« Kura » pour Kurai)
            result[norm(name)] = image
            result.setdefault(norm(path.rsplit("/", 1)[-1]), image)
    return result


def class_portraits(rr: RelationalReader, file_system, data_path: Optional[str]) -> dict:
    """PoE2 : portrait de dialogue de chaque classe de personnage, exporté comme
    `class_portraits/<Classe>.webp` (256 px de haut). Renvoie {classe : chemin de l'image}.
    PoE1 n'en a pas (aucun fichier).
    """
    import os

    from RePoE.parser.util import export_image

    if file_system is None or data_path is None or os.environ.get("REPOE_NO_PORTRAITS"):
        return {}

    def shrink(image):
        if image.height > PORTRAIT_HEIGHT:
            width = round(image.width * PORTRAIT_HEIGHT / image.height)
            image = image.resize((width, PORTRAIT_HEIGHT))
        return image

    base = "Art/Textures/Interface/2D/2DArt/UIImages/InGame/NPCWindow/Portraits/PoE2/Character/"
    result: dict = {}
    for c in table(rr, "Characters"):
        name = c["Name"]
        if not name:
            continue
        slug = re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")
        try:
            file_system.get_file(f"{base}{slug}.dds")
        except Exception:
            continue
        out = f"class_portraits/{slug}.dds"
        if export_image(f"{base}{slug}.dds", data_path, file_system, out, [".webp"], shrink, always=True):
            result[name] = f"class_portraits/{slug}.webp"
    return result


def class_art(rr: RelationalReader, file_system, data_path: Optional[str]) -> dict:
    """PoE2 : blason de chaque classe (bouton du choix de classe, 100 px) et illustration ronde de
    chaque ascendance (512 px). Renvoie {"emblems": {classe: image}, "ascendancies": {ascendance:
    {"class": classe, "art": image}}}.
    """
    import os

    from RePoE.parser.util import export_image

    if file_system is None or data_path is None or os.environ.get("REPOE_NO_PORTRAITS"):
        return {}

    def fit(size):
        def resize(image):
            return image.resize((size, round(image.height * size / image.width))) if image.width > size else image

        return resize

    def slug(name: str) -> str:
        return re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")

    def disc(image):
        # le médaillon n'est pas centré dans le bouton : recadré sur sa partie visible, carrée
        box = image.getchannel("A").getbbox() if image.mode == "RGBA" else None
        if box:
            x0, y0, x1, y1 = box
            side = max(x1 - x0, y1 - y0)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            image = image.crop((round(cx - side / 2), round(cy - side / 2), round(cx + side / 2), round(cy + side / 2)))
        return image

    buttons = "Art/Textures/Interface/2D/2DArt/UIImages/InGame/CharacterCreation/ClassButtons/ClassButton"
    emblems: dict = {}
    for c in table(rr, "Characters"):
        name = c["Name"]
        dds = f"{buttons}{slug(name)}Normal.dds"
        try:
            file_system.get_file(dds)
        except Exception:
            continue
        out = f"class_emblems/{slug(name)}.dds"
        if export_image(dds, data_path, file_system, out, [".webp"], disc, always=True):
            emblems[name] = f"class_emblems/{slug(name)}.webp"
    ascendancies: dict = {}
    for a in table(rr, "Ascendancy"):
        name, path, character = a["Name"], a["PassiveTreeImage"], a["Character"]
        if not name or name.startswith("[") or not path or not character:
            continue
        out = f"ascendancy_art/{slug(name)}.dds"
        if export_image(path, data_path, file_system, out, [".webp"], fit(512), always=True):
            ascendancies[name] = {"class": character["Name"], "art": f"ascendancy_art/{slug(name)}.webp"}
    return {"emblems": emblems, "ascendancies": ascendancies}


def norm(text: str) -> str:
    """Clé de rapprochement : minuscules, sans « the » initial ni ponctuation."""
    text = re.sub(r"^the\s+", "", (text or "").strip(), flags=re.IGNORECASE)
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def portrait_of(n: DatRecord, portraits: dict) -> Optional[str]:
    """Portrait d'un PNJ : colonne Portrait, sinon son nom, son nom court ou la fin de son id."""
    if not portraits:
        return None
    linked = col(n, "Portrait", "NPCPortraitsKey")
    candidates = [
        key_id(linked, "Name") if linked is not None else None,
        n["Name"],
        n["ShortName"],
        n["Id"].rsplit("/", 1)[-1],
    ]
    for c in candidates:
        if c and norm(c) in portraits:
            return portraits[norm(c)]
    return None


def npcs(rr: RelationalReader, file_system=None, data_path: Optional[str] = None) -> dict:
    """Named NPCs with the quests they reward, the services they offer (dialogue categories) and
    their dialogue portrait when they have one (matched by name or short name)."""
    portraits = npc_portraits(rr, file_system, data_path)
    offers = {o["Id"]: key_id(o["QuestKey"]) for o in table(rr, "QuestRewardOffers")}
    result: dict = {}
    for n in table(rr, "NPCs"):
        if not n["Name"]:
            continue
        act = col(n, "Act", default=0)
        if not act:
            m = ACT_IN_PATH.search(n["Id"])
            act = int(m.group(1)) if m else None
        result[n["Id"]] = {
            "name": n["Name"],
            "short_name": n["ShortName"] or None,
            "act": act,
            "gender": n["Gender"] or None,
            "portrait": portrait_of(n, portraits),
            "quests": [],
            "services": [],
        }
    for t in table(rr, "NPCTalk"):
        npc = result.get(key_id(t["NPCKey"]))
        if npc is None:
            continue
        offer = t["QuestRewardOffersKey"]
        quest = offers.get(key_id(offer)) if offer is not None else None
        if quest and quest not in npc["quests"]:
            npc["quests"].append(quest)
        category = key_id(t["Category"])
        if category and category not in npc["services"]:
            npc["services"].append(category)
    return result


def bosses(rr: RelationalReader) -> dict:
    """Monster varieties listed as bosses of a world area."""
    result: dict = {}
    for area in table(rr, "WorldAreas"):
        for m in area["Bosses_MonsterVarietiesKeys"] or []:
            if m is None:
                continue
            boss = result.get(m["Id"])
            if boss is None:
                boss = result[m["Id"]] = {
                    "name": m["Name"],
                    "monster_type": key_id(col(m, "MonsterTypesKey", "MonsterType")),
                    "life_multiplier": m["LifeMultiplier"],
                    "damage_multiplier": m["DamageMultiplier"],
                    "experience_multiplier": m["ExperienceMultiplier"],
                    "tags": ids(col(m, "TagsKeys", "Tags", default=[])),
                    "areas": [],
                }
            if area["Id"] not in boss["areas"]:
                boss["areas"].append(area["Id"])
    return result


def monsters(rr: RelationalReader) -> dict:
    """Named monster varieties with their multipliers, tags, skills and the areas where their packs
    spawn (monster packs: pack entries, pack bosses and additional monsters)."""
    areas_of: dict = {}

    def add(monster, area_ids):
        if monster is None:
            return
        bucket = areas_of.setdefault(monster["Id"], [])
        for a in area_ids:
            if a and a not in bucket:
                bucket.append(a)

    packs: dict = {}
    for p in table(rr, "MonsterPacks"):
        area_ids = ids(col(p, "WorldAreasKeys", "WorldAreas", default=[])) + ids(
            col(p, "WorldAreas2", default=[])
        )
        packs[p["Id"]] = area_ids
        for m in col(p, "BossMonster_MonsterVarietiesKeys", "BossMonsters", default=[]) or []:
            add(m, area_ids)
        for m in col(p, "AdditionalMonsters", default=[]) or []:
            add(m, area_ids)
    for e in table(rr, "MonsterPackEntries"):
        add(e["MonsterVarietiesKey"], packs.get(key_id(e["MonsterPacksKey"]), []))

    result: dict = {}
    for m in table(rr, "MonsterVarieties"):
        name = m["Name"]
        if not name or name.startswith("["):
            continue
        result[m["Id"]] = {
            "name": name,
            "monster_type": key_id(col(m, "MonsterTypesKey", "MonsterType")),
            "life_multiplier": m["LifeMultiplier"],
            "damage_multiplier": m["DamageMultiplier"],
            "experience_multiplier": m["ExperienceMultiplier"],
            "tags": ids(col(m, "TagsKeys", "Tags", default=[])),
            "skills": ids(col(m, "GrantedEffectsKeys", "GrantedEffects", default=[])),
            "areas": [a for a in areas_of.get(m["Id"], []) if a != "NULL"],
        }
    return result
