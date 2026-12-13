from RePoE.parser import Parser_Module
from RePoE.parser.campaign import bosses as export_bosses
from RePoE.parser.util import call_with_default_args, write_any_json


class bosses(Parser_Module):
    def write(self) -> None:
        write_any_json(export_bosses(self.relational_reader), self.data_path, "bosses")


if __name__ == "__main__":
    call_with_default_args(bosses)
