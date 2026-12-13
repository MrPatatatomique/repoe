"""Shared export logic for campaign data (quests, quest items, NPCs, bosses).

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


def npcs(rr: RelationalReader) -> dict:
    """Named NPCs with the quests they reward and the services they offer (dialogue categories)."""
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
