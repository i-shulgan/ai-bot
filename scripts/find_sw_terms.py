"""Независимый детектор остаточных терминов Star Wars в базе знаний.

В отличие от replace_terms.py --check (который проверяет только ключи из
terms_map.json и потому не видит термины, не внесённые в словарь), этот
скрипт извлекает ВСЕ похожие на имена собственные токены из knowledge_base/,
вычитает уже подставленные вымышленные названия и типовые английские слова,
и печатает остаток по убыванию частоты — это кандидаты на утечку.

Запуск:
    python scripts/find_sw_terms.py
"""

import json
import re
from collections import Counter
from pathlib import Path

KB_DIR = Path("knowledge_base")
TERMS_PATH = Path("terms_map.json")

# кандидаты в имена собственные и специфические термины:
#  - слова с заглавной буквы (в т.ч. с апострофом/дефисом): Bossk, Maz, Qui-Gon
#  - буквенно-цифровые коды: DS-1, RZ-1T, R5-D4, CR90
#  - строчные слова (wroshyr, tauntaun): отсеются словарём, если это англ. слово
CANDIDATE_RE = re.compile(r"\b[A-Za-z][A-Za-z']+(?:[- ][A-Z][A-Za-z']+)*\b"
                          r"|\b[A-Z]{1,4}-?\d+[A-Z]?\d*\b")

# типовые английские слова с заглавной (начало предложения, заголовки и т.п.)
# и родовые титулы/понятия, которые не являются собственными именами SW
COMMON = set("""
A An The This That These Those There Then They Their Them It Its He She His Her
When Where While With Without Within After Before During Following However
Although Though Despite Because Under Over Between Among About Against Around
Through Throughout Once Since Until Also Both Each Every All Any Some Most Many
Much More Less Even Ever Never Eventually Meanwhile Later Soon Finally First
Second Third Fourth Fifth Sixth One Two Three Four Five Six Seven Eight Nine Ten
As At By For From In Into Of On To Up Out So Not No Yes If But And Or Nor Yet
According Additionally Nevertheless Shortly Sometime Upon Being Having Thus
Attempting Realizing Agreeing Refusing Arriving Coming Part Due Instead Using
Indeed Ultimately Born Later Meanwhile Together Afterward Afterwards Whether
Description History Biography Personality Powers Abilities Equipment Legacy
Early Life Rise Fall Return Battle War Wars Order High Council Master Masters
Grand General Senator Senate Chancellor Supreme Lord Lords Lady Knight Knights
Queen King Prince Princess Captain Commander Admiral Lieutenant Chairman
Professor Doctor Legion Fort Palace Temple City Town Cities Towns Level Sea
Dune Western Northern Southern Eastern Central Great Old New Native Chosen Rule
Clan Cartel Syndicate Corporation Company Cell Task Force Homestead Checkpoint
Outpost Weapons Factory Alpha Beta Rendezvous Territories Territory Legend Era
Galactic Army Navy Fleet Military Royal Security Governor Viceroy Leader Sister
Brother Mother Father Son Daughter Uncle Aunt Cousin Nephew Niece Family House
Dark Light Black White Red Blue Green Bright Shadow Ghost Twilight Dawn Day
Night Sun Suns Star Stars Moon Moons Prime Crisis Union Academy Archives Code
Path Way Station Base Space Building Class Classes Component Components System
Systems Planet Planets World Worlds Sector Region Galaxy Core Rim Verge Zone
Purge Invasion Siege Attack Assault Defense Mission Campaign Operation Duel
Age Ages Time Times Year Years Decade Century Centuries Millennium Hundred
Inhabitants Population Species Creature Creatures Being Beings People Person
Government Republic Empire Concord Dominion Coalition Uprising Vanguard Accord
Compact Secessionist Freeborn Overlord Chosen Doctrine Dyad Darkness Hardship
Utility Characteristics Culture Society Appearance Biology Overview Usage Design
Production Specifications Capabilities Contents Philosophy Physical
Valeth Morzeth Vantar Grothan Grothans Skrit Skrits Krayven Krayvens Vorgg
Vorggs Nova Ravager Ravagers Oblivion Sphere Spheres Emberblade Emberblades
Skipdrive Skipdrives Skipspace Skiplane Skiplanes Mechanoid Mechanoids Navmech
Navmechs Cryostone Lumen Durrite Dunecrawler Dunecrawlers Pyrocannon Pyrocannons
Pulsegun Pulseguns Directive Novakin Novakins Replica Replicas Ironguard
Ironguards Skimmer Skimmers Skimracer Skimracing Rollmech Rollmechs Gruntox
Landskimmer Umbrablade Lorevault Lorevaults Raiders Raider Fist
Count Eternal Mobile Citadel Open Hand Route Trade Unknown Like Worms Unable
Form Living Techno Fighter Fighters Side Beyond Representative Chief Corps Run
Head Other Standard Evil Furthermore Fortress Act Nonetheless Along Serving Just
Canyon Unlike Division Den Another Nexus Outland Regions Forces Tree Forest
Mining Now Mist Cosmic District Challenge Final Whilst Guard Banking Duchess
Initiate Delta Right Generals General Victory Lava Liberation Creation Prior
Nest Cloud Hunter Hunters Wild Plan Demand Finding Classic Learning Collective
Center Joining Opposition Battles Battle Power Envoy Office Spike Such Long
Several Originally Guild Underworld Knowing Cold Riders Major Minor State Village
Golden Mega Supremacy Elders Point Library Plaza Federal Federation Judicial
Assembly Department Office Cave Beings Living Dead Free Freedom Order Orders
Republic Concord Dominion Empire Imperial Imperials Rebel Rebels Coalition
Standard Classic Prime Grand Elder Younger Master Apprentice Padawan Padawans
Chapter Volume Parts Book Books Story Stories Tale Tales Note Notes Message
Record Records Report Reports File Files Data Information Section Sections Team
Group Crew Squad Squadron Wing Base Bases Camp Camps Post Posts Gate Gates
Wall Walls Ring Rings Field Fields Zone Zones Line Lines Grid Sky Skies Storm
Storms Rain Rains Wind Winds Fire Fires Water Waters Ice Sand Sands Rock Rocks
Fair Foul Kind Good Bad Best Worst High Low Deep Far Near Full Empty Whole
Half Quarter Single Double Triple Multiple Various Numerous Countless Endless
Grandmaster Spaceport Starfighter Starfighters Homeworld Homeworlds Sublight
Repulsorlift Freetown Freeborn Downworld Overworld Midworld Warlord Warlords
Battlefield Battleground Battlefront Battlecruiser Battleship Flagship Starship
Starships Gunship Dropship Warship Warships Wartime Peacetime Lifetime
Offworld Offworlder Offworlders Peacekeeping Peacekeeper Peacekeepers Multi
Repulsor Starfleet Longshot Downtown Uptown Midtown Worldwide
Exahusted Suprise Priate Retrated Percieved Significanty Possibilites
Tatoos Outmanoeuvred Customised Customizations Astrogration Reelection Enounter
Micropositioning Homeschooling Megacorporation Preeminence Facedness Beatean
Abandone Hexogonal Deescalate Prioritized
became began held heard oversaw occupied foresaw overcame blew overthrown awoken
overtook befallen withdrew overran foreseen conferred contend forbidden arose
drew grew knew threw flew slew swore spoke broke chose froze rode wrote drove
strove clung swung stung sprang shrank forbade forsook mistook undertook
homeworld throneworld lifeforms lifeform lifeforu coordinates realspace hideout
lightspeed takeover meantime longtime goodbye goodbyes newfound lifestyle
lifespan lifespans onboard intel comm comms frontline holo feet artwork makeup
database databank databanks girlfriend scrapyard junkyard teenagers gemstone
spacecraft toolkit manpower wayfinder lockdown takeoff trapdoor airlock airborne
expertise medkit caregiver orphanage spacesuit circuitry willpower mainframe
tripwire farmlands backroom rooftops standalone fallout byproduct backstory
download attendees battlegroup subsector arcology skylanes airspeeders spacetime
endgame joyride healthier deadliest mightiest busiest worthier fanciest women
superweapon superweapons bioweapon bioweapons cyborg hologram holoprojector
holocomm holostories holobooks gunship gunships battlecruiser battlecruisers
battlecarrier battlegroup sublight antigrav repulsorlift repulsorlifted snubfighter
starfighter starfighters skyhopper truckspeeder hovertrain viewports viewscreens
navicomputer motivator motivators superlaser rectenna comlink macrobinoculars
wingmen wingman henchmen craftsmen crewmember taskforce codename codenamed
kidnappers detainees heist firefight shootout lockdown checkpoint rainforest
landmasses hellscape spaceworthy spacelanes preemptive preprogrammed reprogrammed
reestablish deescalate disinformation decrypting classifying weaponized customized
retrofitted amplified justified falsified exemplified fortified personified
coordinated coordination purportedly propelling nosedive online newborn babysitter
mudslide overran robotic biotechs biotechnicians synthskin synthstone spacesuit
crosswinds groundquake groundquakes groundswell lavafall microjump micrometeor
supernovae hypermatter warpaint bloodlust willpower circuitry duracrete fortified
disembodied circumbinary extremophile insectoid insectoids
warlord warlords spaceport readouts jetpack knives proud hang mega bio vac box
jai facto summa caf cryo simu conveyor wingspan mothballed erstwhile dynastic
rearguard destruct extendable misaligned reelection repaid outgrown conferring
terrorise beeps worlders heavier enounter confidante favela coven majordomo
datachips datacube hyperfuel loadlifters intermodal outmanoeuvred lockplates
homeschooling megacorporation preeminence customised customizations astrogration
micropositioning facedness beatean abandone hexogonal tatoos possibilites
percieved significanty retrated skytunnels garu tuul onk hallikset qaz shok
has overheard he'd she'd we'd they'd i'd you'd
""".split())


def fictional_terms() -> set:
    raw = json.loads(TERMS_PATH.read_text(encoding="utf-8"))
    raw.pop("_comment", None)
    names = set()
    for value in raw.values():
        for part in re.split(r"[-\s]", value):
            if part:
                names.add(part)
                names.add(part.capitalize())
    return names


def english_words() -> set:
    """Системный словарь английского как стоп-лист: слово из словаря —
    это обычное слово, а не имя собственное Star Wars."""
    path = Path("/usr/share/dict/words")
    if not path.exists():
        return set()
    return {w.strip().lower() for w in path.read_text().splitlines()
            if len(w.strip()) >= 3}


def known_common() -> set:
    return COMMON | english_words()


def normalize(token: str) -> str:
    # снимаем притяжательный суффикс: Vaskar's -> Vaskar, Skrits' -> Skrits
    return re.sub(r"['’]s?$", "", token)


ROMAN_RE = re.compile(r"^[IVXLCDM]+$")


def _in_eng(word: str, eng: set) -> bool:
    """Слово (с учётом простой морфологии) есть в английском словаре."""
    if word in eng:
        return True
    if "'" in word:                                        # didn't, they'd, wouldn't
        stem = word.split("'")[0]
        if stem in eng or (stem.endswith("n") and stem[:-1] in eng):
            return True
    if word.endswith("s") and word[:-1] in eng:            # plural
        return True
    if word.endswith("es") and word[:-2] in eng:           # reaches -> reach
        return True
    if word.endswith("ies") and word[:-3] + "y" in eng:    # cities -> city
        return True
    if word.endswith("ied") and word[:-3] + "y" in eng:    # replied -> reply
        return True
    if word.endswith(("ized", "ised")) and word[:-1] in eng:  # organised
        return True
    if word.endswith(("izes", "ises")) and word[:-1] in eng:
        return True
    if word.endswith("ing") and (word[:-3] in eng or word[:-3] + "e" in eng
                                  or word[:-4] in eng):     # +doubled согласная
        return True
    if word.endswith("ed") and (word[:-2] in eng or word[:-1] in eng
                                 or word[:-3] in eng):      # equipped -> equip
        return True
    if word.endswith("er") and (word[:-2] in eng or word[:-1] in eng):  # larger
        return True
    if word.endswith("ier") and word[:-3] + "y" in eng:    # heavier -> heavy
        return True
    if word.endswith("est") and (word[:-3] in eng or word[:-2] in eng):  # fastest
        return True
    if word.endswith("iest") and word[:-4] + "y" in eng:   # earliest -> early
        return True
    if word.endswith("ves") and (word[:-3] + "fe" in eng   # knives -> knife
                                  or word[:-3] + "f" in eng):
        return True
    if word.endswith("ly") and word[:-2] in eng:           # наречия
        return True
    return False


def is_known(token: str, known: set, eng: set) -> bool:
    """Токен уже подставлен, это обычное слово или английское слово из словаря."""
    if token in known or token.capitalize() in known or len(token) < 3:
        return True
    if ROMAN_RE.match(token):                               # III, VII, IX
        return True
    return _in_eng(token.lower(), eng)


def main() -> None:
    known = fictional_terms() | COMMON
    eng = english_words()
    counter = Counter()
    where: dict[str, set] = {}
    for path in sorted(KB_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        for match in CANDIDATE_RE.findall(text):
            for raw_token in re.split(r"[- ]", match):
                token = normalize(raw_token)
                if is_known(token, known, eng):
                    continue
                counter[token] += 1
                where.setdefault(token, set()).add(path.name)

    print(f"Кандидатов на утечку: {len(counter)} уникальных токенов\n")
    for token, count in counter.most_common():
        files = ", ".join(sorted(where[token])[:3])
        print(f"{count:4}  {token:24} ({files})")


if __name__ == "__main__":
    main()
