from RePoE.parser import Parser_Module
from RePoE.parser.campaign import monsters as export_monsters
from RePoE.parser.util import call_with_default_args, write_any_json


class monsters(Parser_Module):
    def write(self) -> None:
        write_any_json(export_monsters(self.relational_reader), self.data_path, "monsters")


if __name__ == "__main__":
    call_with_default_args(monsters)
