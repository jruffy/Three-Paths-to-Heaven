"""Connected regions, travel gates, and unlock requirements."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Exit:
    side: str
    destination: str
    label: str
    requirement: str = ""
    portal: bool = False


@dataclass(frozen=True)
class Zone:
    key: str
    name: str
    biome: str
    subtitle: str
    exits: tuple[Exit, ...]
    inhabitants: tuple[str, ...] = ()


ZONES = {
    "village": Zone("village", "Great Oak Village", "village", "The roads begin beneath the old oak.", (
        Exit("north", "forest", "Whispering Woods"), Exit("east", "county", "County Road"),
        Exit("west", "farm", "Farmland"), Exit("south", "plains", "Sunlit Plains"),
    ), ("Guild Master", "Guild Assistant", "Shopkeeper", "Villager", "Farmer")),
    "forest": Zone("forest", "Whispering Woods", "forest", "Goblins skulk between the old trees.", (
        Exit("south", "village", "Great Oak Village"), Exit("east", "plains", "Open Plains"),
        Exit("north", "mountains", "High Pass"), Exit("west", "caves", "Bat Cave"),
    )),
    "mountains": Zone("mountains", "The High Mountains", "mountain", "Orcs guard the narrow pass.", (
        Exit("south", "forest", "Whispering Woods"),
    )),
    "caves": Zone("caves", "Gloamstone Caves", "cave", "Monster bats echo in the dark.", (
        Exit("east", "forest", "Whispering Woods"),
    )),
    "plains": Zone("plains", "Sunlit Plains", "plains", "Slimes ripple through the tall grass.", (
        Exit("north", "village", "Great Oak Village"), Exit("west", "forest", "Whispering Woods"),
        Exit("east", "county", "County Road"),
    )),
    "farm": Zone("farm", "Miller's Farm", "farm", "Plant, harvest, and tend the livestock.", (
        Exit("east", "village", "Great Oak Village"),
    ), ("Farmer", "Cows", "Pigs", "Chickens", "Sheep")),
    "county": Zone("county", "The County", "county", "A crossroads of small regional stories.", (
        Exit("west", "village", "Great Oak Village"), Exit("south", "plains", "Sunlit Plains"),
        Exit("east", "port", "Sea Port"), Exit("north", "capital", "Capital Gate", "level10_or_pass"),
        Exit("southwest", "church", "Church and Monument"),
    ), ("County Reeve", "Villager")),
    "port": Zone("port", "Greywake Sea Port", "port", "Cast a line where the tide turns silver.", (
        Exit("west", "county", "The County"),
    ), ("Fisher" ,)),
    "church": Zone("church", "Church and Monument", "church", "Two old portals glow at the monument.", (
        Exit("east", "county", "The County"), Exit("north", "capital", "Capital Monument", portal=True),
        Exit("portal", "nether", "Netherworld Portal", "level30", portal=True),
    ), ("Bishop", "Priest")),
    "capital": Zone("capital", "The Capital", "capital", "The crown city rises beyond the stone walls.", (
        Exit("south", "county", "The County"), Exit("portal", "church", "Monument Portal", portal=True),
    ), ("King", "Bishop", "Shopkeeper", "Royal Guard", "Villager")),
    "nether": Zone("nether", "The Netherworld", "nether", "Magma churns beneath the Dragon's stage.", (
        Exit("south", "church", "Church Portal", portal=True),
    )),
}


def travel_requirement(exit_gate: Exit, level: int, capital_pass: bool) -> str | None:
    if exit_gate.requirement == "level10_or_pass" and level < 10 and not capital_pass:
        return "The Capital requires level 10 or a Capital Pass."
    if exit_gate.requirement == "level30" and level < 30:
        return "The Netherworld portal opens at level 30."
    return None
