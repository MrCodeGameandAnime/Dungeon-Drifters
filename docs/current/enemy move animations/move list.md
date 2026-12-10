The current `dungeon` branch, commit `dcc58a4`, contains **30 registered enemy archetypes across six factions**, including their bosses.

# **Dungeon Drifters: Enemy move catalog**

## **1. Goblins**

| Enemy           | Moves                                                          | Count |
| --------------- | -------------------------------------------------------------- | ----- |
| Goblin          | Slash, Jumping Slash                                           | 2     |
| Goblin Warrior  | Cleaver Strike, Shieldbreaker Chop                             | 2     |
| Goblin Shaman   | Crooked Staff, Cinder Hex, Blight Spark                        | 3     |
| Goblin Elite    | Veteran Slash, Butcher’s Advance, Executioner’s Drop           | 3     |
| **Goblin Lord** | King’s Cleaver, Iron Decree, Black Banner Flame, Tyrant’s Ruin | 4     |

**Faction total: 14 moves.**

## **2. Cavern Beasts**

| Enemy             | Moves                                                      | Count |
| ----------------- | ---------------------------------------------------------- | ----- |
| Cave Skitterer    | Scuttling Bite, Raking Claws                               | 2     |
| Venomfang Spider  | Fang Pierce, Venomous Lunge                                | 2     |
| Stoneback Lurker  | Carapace Bash, Crushing Roll                               | 2     |
| Gloomfang Ravager | Gloomfang Rend, Savage Pounce, Predator’s Fury             | 3     |
| **Burrowmaw**     | Crushing Jaws, Tremor Slam, Abyssal Rend, Devouring Charge | 4     |

**Faction total: 13 moves.**

Stoneback Lurker also has the Defend capability.

## **3. Undead**

| Enemy                 | Moves                                                         | Count |
| --------------------- | ------------------------------------------------------------- | ----- |
| Hollow Skeleton       | Rusted Slash, Rattling Strike                                 | 2     |
| Graveguard            | Grave Mace, Burial Slam                                       | 2     |
| Crypt Wraith          | Spectral Touch, Soulfire, Hollow Invocation                   | 3     |
| Grave Revenant        | Deathbound Cleave, Relentless Advance, Funeral Stroke         | 3     |
| **Ossuary Sovereign** | Ossuary Blade, Grave Command, Necrotic Crown, Kingdom of Dust | 4     |

**Faction total: 14 moves.**

Graveguard also has the Defend capability.

## **4. Varkh**

| Enemy              | Moves                                                                 | Count |
| ------------------ | --------------------------------------------------------------------- | ----- |
| Varkh Scout        | Serrated Cut, Crossing Slash                                          | 2     |
| Varkh Lancer       | Piercing Thrust, Stonepiercer                                         | 2     |
| Varkh Seer         | Ritual Blade, Deepfire, Umbral Lance                                  | 3     |
| Varkh Warwarden    | Warden’s Cleave, Bonebreaker, Severing Arc                            | 3     |
| **Varkh Overlord** | Sovereign’s Blade, Subjugation, Blackstone Invocation, Dominion’s End | 4     |

**Faction total: 14 moves.**

Varkh Warwarden also has the Defend capability.

## **5. Reliquary**

| Enemy                 | Moves                                              | Count |
| --------------------- | -------------------------------------------------- | ----- |
| Reliquary Servitor    | Relic Strike, Stonehand                            | 2     |
| Reliquary Sentinel    | Tidal Mace, Stoneward Slam                         | 2     |
| Reliquary Scribe      | Inscribed Staff, Sealed Verse, Forbidden Testament | 3     |
| Reliquary Bulwark     | Vault Hammer, Bastion Crush                        | 2     |
| **Tidebound Curator** | Archive Cleave, Undertow Index, Final Catalogue    | 3     |

**Faction total: 12 moves.**

Reliquary Sentinel and Reliquary Bulwark also have the Defend capability.

## **6. Corrupted**

| Enemy            | Moves                                                    | Count |
| ---------------- | -------------------------------------------------------- | ----- |
| Cinder Wretch    | Cinder Claw, Distorted Lunge                             | 2     |
| Drowned Stalker  | Undercut, Riptide Crossing                               | 2     |
| Brine Oracle     | Reedpoint, Saltglass Lance, Drowned Script               | 3     |
| Ashbound Hound   | Cinder Bite, Ashfall Pounce                              | 2     |
| **Ashen Regent** | Cindersteel Sweep, Ashfall Verdict, Regent’s Last Decree | 3     |

**Faction total: 12 moves.**

## **Complete enemy inventory**

Archetypes

# **30**

Attack moves

# **79**

Bosses

# **6**

**Moves per faction**

Goblins

14

Cavern Beasts

13

Undead

14

Varkh

14

Reliquary

12

Corrupted

12

## **Animation production inventory**

Assuming we create a dedicated animation for each move and each basic character state:

| Animation        | Quantity |
| ---------------- | -------- |
| Idle             | 30       |
| Physical attacks | 58       |
| Magical attacks  | 20       |
| Hybrid attacks   | 1        |
| Hurt             | 30       |
| Death            | 30       |
| Defend           | 5        |
| **Total**        | **174**  |

This excludes separate VFX, movement animations and any shared animation optimizations.

**Verification:** All 30 enemy archetypes and their 79 named moves have been retrieved from the repository. The animation inventory is a proposed production count rather than an engine requirement. No files were modified.
