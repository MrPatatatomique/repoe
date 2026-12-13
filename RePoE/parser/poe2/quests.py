from RePoE.parser import Parser_Module
from RePoE.parser.campaign import quest_items, quests as export_quests
from RePoE.parser.util import call_with_default_args, write_any_json


class quests(Parser_Module):
    def write(self) -> None:
        write_any_json(export_quests(self.relational_reader), self.data_path, "quests")
        write_any_json(quest_items(self.relational_reader), self.data_path, "quest_items")


if __name__ == "__main__":
    call_with_default_args(quests)
