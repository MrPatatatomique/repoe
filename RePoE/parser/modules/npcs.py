from RePoE.parser import Parser_Module
from RePoE.parser.campaign import npcs as export_npcs
from RePoE.parser.util import call_with_default_args, write_any_json


class npcs(Parser_Module):
    def write(self) -> None:
        write_any_json(export_npcs(self.relational_reader, self.file_system, self.data_path), self.data_path, "npcs")


if __name__ == "__main__":
    call_with_default_args(npcs)
