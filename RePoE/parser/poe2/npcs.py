from RePoE.parser import Parser_Module
from RePoE.parser.campaign import class_art, class_portraits
from RePoE.parser.campaign import npcs as export_npcs
from RePoE.parser.util import call_with_default_args, write_any_json


class npcs(Parser_Module):
    def write(self) -> None:
        write_any_json(export_npcs(self.relational_reader, self.file_system, self.data_path), self.data_path, "npcs")
        # portraits des classes (point de départ de l'arbre dans poe-tool)
        portraits = class_portraits(self.relational_reader, self.file_system, self.data_path)
        write_any_json(portraits, self.data_path, "class_portraits")
        # blasons des classes et illustrations des ascendances
        write_any_json(class_art(self.relational_reader, self.file_system, self.data_path), self.data_path, "class_art")


if __name__ == "__main__":
    call_with_default_args(npcs)
