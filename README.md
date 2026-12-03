# Great Oak Medieval Realms

A playable, single-player 2D Python adventure built with Pygame. The current build includes animated procedural scenery and characters, local accounts, three classes, regional travel, gates, combat, infinite quests, a farm, fishing, shops, equipment, Gold, and Tokens.

Named NPCs use their matching transparent sprites from `NPC/sprites/`, and farm crops now render slightly larger and higher above their plots.

Background music is loaded from `sound track/` in file modified-time order: the first track loops in the village, county, capital, church, farm, and port; the second loops in the goblin, bat, slime, and orc regions; the third loops in the Netherworld. Music continues without restarting between zones that share a track.

Open the pause menu with `Esc` to adjust music volume using the slider, `+` / `-` buttons, or the left and right arrow keys.

## Run

Python 3.10+ is recommended. From PowerShell in this folder:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
.\Run Game.bat
```

In VS Code, press `Ctrl+Shift+B` and choose **Run Great Oak RPG**. This task passes the executable and script path separately, so spaces in the project folder do not break PowerShell parsing. You can also launch the game with `.\Run Game.bat`.

The image in `Log in/login image.jfif` is used behind the welcome screen, sign-in, account creation, and account recovery forms.

Use `WASD` or arrow keys to move. Reach a labeled edge gate to travel. After signing in, choose Warrior, Mage, or Marksman; each class keeps its own level, inventory, quests, farm, and world progress, and switching back restores that character. Saves update automatically every 20 seconds and when you quit or make important progress. Older single-character saves are retained as that character's profile. `E` interacts with nearby NPCs and objects; buy wheat, cabbage, corn, or carrot seeds from the Great Oak Village shopkeeper, then choose that seed's button beside an empty plot at Miller's Farm. Right-click still plants the first seed in your pack. Matching crop images from `Crops/` show each plant's growth stage. Crops take two real-time minutes to grow; harvested seed varieties yield their matching crop. `Space` performs a basic attack with your equipped weapon. Wooden bows and staffs only allow basic attacks; upgraded bows unlock Marksman skills on `J` / `K` / `L`, and upgraded Mage staffs unlock Ball Lightning on `J`, Water Ball on `K`, and Fire Ball on `L`. Warriors retain their class skills. `1` / `2` / `3` use Health / Mana / Stamina potions. Health Potions restore 30% of max HP and stack up to 30; Mana Potions restore 50% of max MP and stack up to 20. Skills and potions consume Mana or Stamina as appropriate. `Shift` sprints, `I` opens the categorized pack, `P` opens attribute training, `T` opens Token top-up information, and `Esc` pauses. The pack groups weapons, potions, ability items, trade goods, crops, and seeds. The Traveler Merchant buys crops and trade goods only; weapons, potions, ability items, and seeds cannot be sold. Earn one attribute point every five levels and spend it on agility, ability-skill damage, HP, Luck, or MP. Luck Potions I–III from the Capital Shop increase Luck for 10 minutes; Luck Potion IV is crafted and lasts one hour. Luck improves item-drop odds and mob Gold rewards. Enemy Gold rewards are otherwise reduced to make buying gear a longer-term grind. Save data is stored locally in `game_database.db`.

Marksman Space attacks use a small transparent arrow; the J/K/L skills use their matching transparent attack sprites. Projectiles deal damage when they reach their target.

## Real-Time Password Reset

Account passwords are salted PBKDF2 hashes. Reset codes are six digits, expire after 10 minutes, and allow five attempts. For Gmail, enable 2-Step Verification on the sending Google account and create an App Password. Set `RPG_GMAIL_ADDRESS` and `RPG_GMAIL_APP_PASSWORD` in the environment where the game runs; Gmail uses `smtp.gmail.com` over SSL on port 465 by default. In PowerShell, set them for the current session before starting the game:

```powershell
$env:RPG_GMAIL_ADDRESS = "your-address@gmail.com"
$env:RPG_GMAIL_APP_PASSWORD = "your-16-character-app-password"
python main.py
```

Use the Google App Password, not the account's regular password. Keep it private and never commit it. Alternatively, configure a generic SMTP server through `RPG_SMTP_HOST`, `RPG_SMTP_PORT`, `RPG_SMTP_USERNAME`, `RPG_SMTP_PASSWORD`, and `RPG_SMTP_FROM`. To send SMS when a user enters their phone number, configure `RPG_TWILIO_ACCOUNT_SID`, `RPG_TWILIO_AUTH_TOKEN`, and `RPG_TWILIO_FROM_NUMBER`; phone numbers must be stored in international format. Username and email reset requests go to the account's registered email. The UI uses the same success message for unknown accounts.

## Regions and Progression

Great Oak Village connects to the woods, plains, farm, and county. County roads connect to the Sea Port, Church and Monument, and the guarded Capital. Capital travel requires level 10 or a Capital Pass; the Guild Assistant sells a pass for Gold. The Church monument links to the Capital and a Netherworld portal that requires level 30. Goblins, Orcs, Monster Bats, Slimes, and the Nether Dragon scale with hero level. Guild and County NPCs generate unlimited slay and gathering missions. The Farmer offers a planting quest for three seeds, with Gold, XP, and a bonus farm item as rewards. Plant seeds in the farm plots; crops mature after two real-time minutes, including while the game is closed, and can then be harvested for two crops.

Most game art uses Pygame primitives. Regular mobs respawn promptly after the last mob in a zone is defeated; the Nether Dragon keeps its longer boss respawn timer. The Nether Dragon uses transparent PNG sprite frames converted from the original PDFs in `mobs/Dragon/frames/`, including directional and attack animations. It appears five times the hero sprite's width, spawns five levels above the hero, and immediately pursues heroes anywhere in the Netherworld until it can attack. Its high, hero-level-scaled health and damage make it a challenging boss to prepare for. Real-money top-up details are informational only: this offline build does not take or verify payments and will not issue Tokens for a transfer.

Matching equipment and potion art from `items/` appears as uniform, transparent thumbnails in the Capital Shop.

## Slime Drops and Capital Crafting

The Plains spawn Green, Blue, and Red Slimes using 70:30:10 weighted odds and their animated sprites from `mobs/Green Slimes/`, `mobs/Blue Slimes/`, and `mobs/Red Slimes/`. Slime loot rolls independently, so multiple rewards can drop together. Slime Strings can be sold to the Traveler Merchant. Equip the Green Slime Ring to take 30% less damage from slimes, the Blue Slime Ring to gain 50% maximum Mana, or the rare Red Slime Ring for 2x Luck, 1.5x Attack, and 2x maximum Mana.

Open the Capital Shop and choose **CRAFT** to make:

- **Luck Potion IV**: 500 Green Slime Balls and 1 Glow Mushroom; +75% Luck for 1 hour.
- **Mana Potion II**: 500 Blue Slime Balls and 1 Glow Mushroom; doubles maximum Mana for 1 hour.
- **Eternity Potion**: 5 Red Slime Cores, 750 Red Slime Balls, 10 Mushrooms, and 30 Health Potions; permanently multiplies maximum HP by 5. It can only be used once per character.

## Tests

```powershell
python -m unittest discover -s tests -v
python main.py --smoke
```

## Codex in VS Code

Install the recommended **Codex – OpenAI's coding agent** extension (`openai.chatgpt`) when prompted by VS Code. Open the Codex panel and sign in with either an eligible ChatGPT account or an OpenAI API key. API-key usage is billed through your OpenAI Platform account at standard API rates; keep keys in Codex's sign-in flow and never add them to project files.

Codex works directly with this repository in VS Code. The previous Continue/Cline configuration for the FreeLLMAPI-compatible router has been removed.
