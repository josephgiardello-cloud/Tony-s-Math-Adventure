"""Optional story routes earned from distinct skills, never from stars."""
from __future__ import annotations

from dataclasses import dataclass, field
from collections.abc import Iterable

from learning import CATALOG, JSONValue
from curriculum.standards import LEAF_STANDARDS, STANDARD_BY_ID


@dataclass(frozen=True)
class Location:
    key: str
    grade: int
    required: int
    name: str
    collectible: str
    intro: str
    beats: tuple[str, ...]

    @property
    def finale(self) -> str:
        return f"{self.name} mission complete! {self.beats[-1]}"


Mission = tuple[str, str, str, tuple[str, ...]]
MISSIONS: tuple[tuple[Mission, ...], ...] = (
    (
        ("Fern Bridge", "Fern Compass", "Dot needs a safe crossing for a baby dinosaur. Let's rebuild Fern Bridge!",
         ("Dot spots the first stepping stone.", "A sturdy support rises from the river.",
          "The bridge deck clicks into place.", "Soft fern rails line the crossing.",
          "Dot checks the bridge's footing.", "A rope guides the little travelers.",
          "The bridge holds steady above the water.", "Dot waves the family forward.",
          "The baby dinosaur takes its first step.", "The family crosses safely and waves to Dot!")),
        ("Hidden Nest", "Speckled Egg Charm", "A tiny dinosaur cannot find its nest. Help Dot follow the forest clues!",
         ("Dot finds a little footprint.", "A trail of feathers points uphill.",
          "The bushes reveal a hidden path.", "A warm nest appears behind the ferns.",
          "Dot listens for a familiar call.", "The trail bends around a tall tree.",
          "A soft chirp comes from the nest.", "Dot clears a way through the leaves.",
          "The little dinosaur hears its family.", "The nest family is together again!")),
        ("Valley Lookout", "Dino Explorer Badge", "Dot is planning a valley picnic. Help everyone reach the lookout!",
         ("Dot marks a gentle trail.", "Picnic packs reach the first resting spot.",
          "A fallen branch rolls clear.", "Bright flags guide the smaller dinosaurs.",
          "Dot checks the trail markers.", "Friends carry blankets up the hill.",
          "A shady picnic spot is ready.", "The dinosaurs gather near the lookout.",
          "The last picnic pack reaches the top.", "The whole valley joins a sunset picnic!")),
    ),
    (
        ("Watering Trail", "Lion Paw Token", "Leo wants to reopen a trail to the watering hole. Let's help the animals!",
         ("Leo finds the old trail marker.", "A muddy patch gets a stepping-stone path.",
          "The next sign points toward the water.", "Branches move away from the trail.",
          "Leo checks the path for stones.", "A young zebra joins the group.",
          "The trail curves past a shady tree.", "Everyone can see the watering hole.",
          "The thirsty animals follow Leo.", "Fresh water and happy splashes welcome everyone!")),
        ("Canopy Camp", "Canopy Lantern", "Leo's friends are building a shady camp. Help them get ready before sunset!",
         ("Leo chooses a shady clearing.", "The first tent stands tall.",
          "A supply basket reaches the camp.", "Leaf canopies stretch between the trees.",
          "Friends arrange soft sleeping mats.", "Leo checks that each tent is ready.",
          "A story circle forms by the camp.", "The sky begins to glow orange.",
          "The lanterns glow along the path.", "The animals settle in for stories under the stars!")),
        ("Sunset Parade", "Safari Ribbon", "Leo is organizing a sunset parade. Help every animal find its place!",
         ("Leo opens the parade route.", "The first colorful banner goes up.",
          "A little drum cart starts rolling.", "The giraffes join the marching line.",
          "Leo checks the parade signs.", "A chorus practices its song.",
          "The elephants carry a bright banner.", "The dancers gather behind the drums.",
          "The last lantern reaches the front.", "The safari parade fills the sunset with music!")),
    ),
    (
        ("Station Square", "Town Train Ticket", "Rosie has supplies for the new town station. Help get the first train ready!",
         ("Rosie opens the station gate.", "The first delivery reaches the platform.",
          "A sign lights up above the ticket booth.", "The luggage cart finds its place.",
          "Rosie checks the platform signs.", "Passengers gather behind the safety line.",
          "The station lights shine brightly.", "A bell announces the approaching train.",
          "The conductor gives Rosie a wave.", "The first town train rolls into the station!")),
        ("River Market", "Market Basket Pin", "Rosie is helping neighbors open a riverside market. Let's prepare the stalls!",
         ("Rosie clears a path beside the river.", "The first market stall opens.",
          "Fresh deliveries fill the baskets.", "A bright awning shades the fruit.",
          "Rosie checks the walking paths.", "A baker arranges warm bread.",
          "Flowers brighten the market entrance.", "The stallkeepers greet each other.",
          "The neighbors set out their signs.", "The river market opens with a cheerful welcome!")),
        ("Clocktower Plaza", "Clocktower Key", "The plaza clock has stopped. Help Rosie bring the town celebration back on time!",
         ("Rosie finds the clocktower door.", "The repair kit reaches the stairs.",
          "A missing gear slides into place.", "The clock hands begin to move.",
          "Rosie checks the clock's gears.", "The pendulum swings back and forth.",
          "Neighbors gather in the plaza.", "The hands move toward the hour.",
          "The plaza lanterns flicker on.", "The clock chimes as the town celebration begins!")),
    ),
    (
        ("Lagoon Landing", "Lagoon Shell", "Polly needs a safe landing for the crew's supply boat. Let's build a little dock!",
         ("Polly spots a sheltered landing.", "The first dock post settles into the sand.",
          "Wooden planks span the water.", "A rope rail keeps the crew safe.",
          "Polly checks the dock's knots.", "A landing rope is ready.",
          "The crew clears space for supplies.", "A lantern shines beside the dock.",
          "The supply boat follows the lantern.", "The crew lands safely with all its supplies!")),
        ("Coral Pass", "Coral Map Token", "A gentle route through the coral is missing from the map. Help Polly chart it!",
         ("Polly finds the first coral marker.", "The map reveals a quiet channel.",
          "A reef marker shows the next turn.", "The lookout spots clear water ahead.",
          "Polly checks the reef on the map.", "The crew steers around a coral shelf.",
          "Another marker confirms the route.", "The ship reaches the channel entrance.",
          "The crew raises the safe-passage flag.", "The ship glides through Coral Pass without a scratch!")),
        ("Beacon Island", "Beacon Medallion", "Beacon Island's light has gone dark. Help Polly guide the ships home!",
         ("Polly finds the island trail.", "The lantern oil reaches the hill.",
          "A sturdy ladder leads to the beacon.", "The great mirror turns toward the sea.",
          "Polly cleans the beacon glass.", "The crew checks the lantern wick.",
          "A ship appears beyond the island.", "The mirror is ready to reflect the light.",
          "The beacon spark catches the lantern.", "A warm light guides the whole fleet home!")),
    ),
    (
        ("Gear Garden", "Copper Flower", "Bolt's garden robots need a watering system. Let's bring the Gear Garden to life!",
         ("Bolt finds a dry garden bed.", "The first water pipe clicks into place.",
          "A little pump begins to hum.", "The sprinkler arms turn toward the flowers.",
          "Bolt checks the pipe joints.", "A garden robot tests the water flow.",
          "Drops sparkle over the first flowers.", "The last sprinkler turns into position.",
          "A soft spray reaches the last bed.", "Metal flowers bloom in every color!")),
        ("Robot Rail", "Robot Rail Pass", "Bolt is building a rail link between workshops. Help connect the robot neighborhood!",
         ("Bolt marks the first rail section.", "The station platform locks into place.",
          "A bridge carries the rails across the gap.", "The signal lamps switch on.",
          "Bolt checks the rail connections.", "The station clock lights up.",
          "Robot neighbors gather on the platform.", "The signal shows the track is clear.",
          "A little robot train leaves the workshop.", "The new rail line connects all the neighbors!")),
        ("Sky Workshop", "Silver Propeller", "Bolt's flying repair team needs a rooftop workshop. Help prepare its first launch!",
         ("Bolt finds a sturdy rooftop.", "The lift carries up the tool crates.",
          "A landing pad unfolds in the sunshine.", "The repair gliders line up for testing.",
          "Bolt checks the gliders' wings.", "The team packs its repair tools.",
          "The landing pad lights up.", "Everyone gathers for the launch.",
          "The windsock points toward a clear sky.", "The flying team launches from its new workshop!")),
    ),
    (
        ("Lantern Gate", "Dragon Lantern", "Ember wants to welcome travelers after dark. Help light the castle's Lantern Gate!",
         ("Ember opens the old gatehouse.", "The first lantern finds its hook.",
          "A trail of lights reaches the bridge.", "The gate wheels begin to turn.",
          "Ember checks the gate wheels.", "The bridge is clear for travelers.",
          "Small lanterns illuminate the path.", "A warm light reaches the archway.",
          "Ember lights the great welcome lantern.", "Travelers arrive beneath a glowing archway!")),
        ("Crystal Library", "Crystal Bookmark", "The castle's story crystals are out of place. Help Ember reopen the library!",
         ("Ember unlocks the reading room.", "The first crystal returns to its shelf.",
          "A rolling ladder reaches the upper stories.", "Reading lamps light the quiet corners.",
          "Ember dusts the reading tables.", "A dragon sorts the picture books.",
          "The shelves shine in the lamplight.", "Readers gather outside the door.",
          "The last story crystal begins to glow.", "The library opens for a night of dragon stories!")),
        ("Dragon Festival", "Festival Crown", "Ember is planning a festival for dragons big and small. Help set the castle stage!",
         ("Ember raises a festival banner.", "The first game stall opens.",
          "A snack cart rolls into the courtyard.", "The musicians take their places.",
          "Ember checks the festival signs.", "The dragons practice their dance.",
          "The snack cart opens its window.", "Friends gather around the stage.",
          "Tiny lanterns float above the stage.", "The dragon festival begins with a joyful roar!")),
    ),
    (
        ("Reef Station", "Reef Research Pin", "Dr. Inkwell needs a safe reef station. Help the research crew settle in!",
         ("The crew finds a sandy landing.", "The first research pod anchors safely.",
          "A supply tube links the pods.", "Soft lamps light the reef path.",
          "The crew checks each pod's seal.", "A sensor records the water temperature.",
          "Dr. Inkwell prepares the field notebook.", "The team dims the lights for nearby fish.",
          "The observation window opens.", "The crew begins studying the reef without disturbing it!")),
        ("Glow Cavern", "Glow Pearl", "A gentle glow leads into a hidden cavern. Help Dr. Inkwell explore it carefully!",
         ("Dr. Inkwell marks the cavern entrance.", "A guide rope follows the first tunnel.",
          "The crew finds a sheltered resting spot.", "A small camera glides into the next chamber.",
          "The camera sends a clear picture.", "Dr. Inkwell notes the cavern's shape.",
          "The crew follows the guide rope.", "A gentle glow fills the next chamber.",
          "The lamps dim to protect the wildlife.", "Glowing sea creatures reveal a hidden underwater garden!")),
        ("Deep Observatory", "Ocean Star Lens", "Dr. Inkwell is building an observatory for the deep sea. Help prepare the first watch!",
         ("The observatory base reaches the seabed.", "The first window seals into its frame.",
          "A listening sensor unfolds outside.", "The control panel comes to life.",
          "The crew checks the listening sensor.", "A gentle current passes the window.",
          "Dr. Inkwell adjusts the controls.", "The team prepares its observation notes.",
          "The viewing dome slowly opens.", "The crew watches a peaceful parade of deep-sea life!")),
    ),
    (
        ("Temple Steps", "Temple Leaf Seal", "Juniper has found an overgrown temple entrance. Help open a safe path!",
         ("Juniper finds the first stone step.", "Loose vines lift away from the railing.",
          "A missing stepping stone fits its place.", "A shaded resting spot appears.",
          "Juniper checks the stone railing.", "The path curves toward the entrance.",
          "A carved sign appears beneath the vines.", "The group reaches the final steps.",
          "The last trail marker points to the entrance.", "The temple doors open onto a quiet courtyard!")),
        ("Lava Canal", "Obsidian Waterwheel", "A warm canal powers the temple gardens. Help Juniper restore its waterwheel safely!",
         ("Juniper checks the protected walkway.", "A supply cart reaches the control gate.",
          "The first wheel paddle fits into place.", "The canal gate opens a little.",
          "Juniper checks the wheel's supports.", "The crew clears the water channel.",
          "A paddle catches the flowing water.", "The garden pipes are ready.",
          "The great waterwheel begins to turn.", "Gentle power brings the temple gardens back to life!")),
        ("Summit Sanctuary", "Summit Feather", "Juniper wants to restore a mountain sanctuary. Help prepare a home for the birds!",
         ("Juniper marks a sheltered trail.", "A basket of nesting supplies reaches the ridge.",
          "The first bird shelter stands firm.", "A little pond fills with clear water.",
          "Juniper checks the sheltered nests.", "Seeds are placed near the pond.",
          "The trail signs point to the sanctuary.", "A bird calls from the ridge.",
          "Wind chimes ring beside the entrance.", "Mountain birds return to their peaceful sanctuary!")),
    ),
    (
        ("Moon Garden", "Moon Blossom", "Nova's crew needs a garden on the moon. Help build a cozy growing dome!",
         ("Nova selects a sunny landing site.", "The first dome panel locks into place.",
          "A water tank connects to the planting beds.", "Soft grow lights switch on.",
          "Nova checks the dome's water supply.", "The crew fills the planting beds.",
          "A seedling reaches toward the light.", "The garden paths are ready.",
          "The crew plants the final seed tray.", "The first moon blossoms open inside the dome!")),
        ("Comet Depot", "Comet Cargo Badge", "Nova is preparing a supply depot for passing explorers. Help organize the first delivery!",
         ("Nova marks the depot's landing lane.", "The first cargo pod docks safely.",
          "A little rover carries supplies inside.", "The storage lights show clear routes.",
          "Nova checks the cargo labels.", "The rover parks beside the storage bay.",
          "A landing beacon lights the lane.", "The crew prepares the welcome station.",
          "The depot sends a welcome signal.", "An explorer ship arrives for a friendly resupply stop!")),
        ("Star Observatory", "Starlight Prism", "Nova has found a perfect spot to watch the stars. Help open the new observatory!",
         ("Nova anchors the observatory platform.", "The telescope base unfolds.",
          "A mirror turns toward the dark sky.", "The crew checks the viewing controls.",
          "Nova checks the telescope mirror.", "The crew aligns the viewing controls.",
          "A star map appears on the screen.", "Everyone gathers at the eyepiece.",
          "The observatory dome slides open.", "A new constellation shines through the telescope!")),
    ),
)
LOCATIONS = tuple(Location(f"{grade}:{tier}", grade, tier, *mission)
                  for grade, missions in enumerate(MISSIONS)
                  for tier, mission in enumerate(missions, 1))
LOCATION_BY_KEY = {location.key: location for location in LOCATIONS}


@dataclass
class ExpeditionProgress:
    skills: set[str] = field(default_factory=set[str])
    applications: set[str] = field(default_factory=set[str])

    def _legacy_targets(self) -> set[str]:
        standards = {CATALOG[key].standard for key in self.skills}
        return {leaf.id for leaf in LEAF_STANDARDS if leaf.id in standards or leaf.parent in standards}

    def count(self, grade: int) -> int:
        if type(grade) is not int or not 0 <= grade < len(MISSIONS):
            raise ValueError("unknown expedition grade")
        return (sum(CATALOG[key].grade == grade for key in self.skills)
                + sum(STANDARD_BY_ID[key].grade == grade for key in self.applications - self._legacy_targets()))

    def unlocked(self, location: Location) -> bool:
        return self.count(location.grade) >= location.required

    def refresh(self, targets: Iterable[str]) -> tuple[Location, ...]:
        earned = set(targets)
        if not earned <= {leaf.id for leaf in LEAF_STANDARDS}:
            raise ValueError("Invalid qualified expedition targets")
        before = {location.key for location in LOCATIONS if self.unlocked(location)}
        self.applications.update(earned - self._legacy_targets())
        return tuple(location for location in LOCATIONS
                     if location.key not in before and self.unlocked(location))

    def to_data(self) -> dict[str, JSONValue]:
        skills: list[JSONValue] = [key for key in sorted(self.skills)]
        applications: list[JSONValue] = [key for key in sorted(self.applications)]
        return {"skills": skills, "applications": applications}

    @classmethod
    def from_data(cls, data: JSONValue) -> ExpeditionProgress:
        if not isinstance(data, dict) or set(data) != {"skills", "applications"}:
            raise ValueError("invalid expedition progress")
        skills = data["skills"]
        if (not isinstance(skills, list) or
                any(not isinstance(key, str) or key not in CATALOG for key in skills)):
            raise ValueError("invalid expedition skill marks")
        marks = {key for key in skills if isinstance(key, str)}
        if len(marks) != len(skills):
            raise ValueError("duplicate expedition skill marks")
        applications = data["applications"]
        allowed = {leaf.id for leaf in LEAF_STANDARDS}
        if (not isinstance(applications, list) or any(
            not isinstance(key, str) or key not in allowed for key in applications
        )):
            raise ValueError("invalid application marks")
        targets = {key for key in applications if isinstance(key, str)}
        if len(targets) != len(applications):
            raise ValueError("duplicate application marks")
        return cls(marks, targets)
