# AVATAR — Spirits of the Four Nations

A playable, original fan adventure built with **Pygame + ModernGL**. Actual third-person 3D rendering, an original spirit-world story, four permanent character classes, elemental combat, level 50 progression, and an authoritative 1–4 player world.

## Launch

On this Mac, double-click **Launch Spirits.command**. Dependencies are already installed in `.venv`.

On another computer, install Python **3.11 or newer**, then:

```sh
cd avatar-spirits
python3 -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python main.py
```

Windows users can also double-click **Launch Spirits.bat** (or **Launch Spirits.exe**). Use a graphics driver supporting **OpenGL 3.3**; a desktop session is necessary. A resizable 1280×800 game window opens by default; **Instellingen** lets you switch window resolution, toggle fullscreen, adjust screen shake, and cycle four graphics quality presets (Hoog, Middel, Laag, Zeer laag). Lower presets render at a reduced internal resolution and cut shadows, grass, reflections, fog, bloom, small pebbles, view distance and particle counts, so low-end PCs stay playable. Start with a preset directly using `python main.py --quality low` (high, medium, low or minimal). Audio failure is non-fatal. Linux may require SDL/OpenGL packages supplied by its distribution. First launch spends a few seconds building meshes and synthesizing audio.

## Het mistbaken

Choose **Het mistbaken** on the title screen to begin at the signal house. Read the log with your interact key (default **E**), then use the instrument again to hear and see the pilot signal. Walk to the three named bells to repeat it. Complete both signals and meet Ise at the new pier to receive the pilot light. Activate the pilot light in your inventory to follow golden sparks to the nearest unopened chest. Each character keeps their completed signals, the restored harbour and the wearable light. The journal and compass also lead here during a journey.

## Het lichtspoor

Choose **Het lichtspoor** on the title screen, or open the journal during a journey. Follow the compass to the watchpost at the entrance to Lantern Haven. Read the inscription with your interact key (default **E**), then use the landmarks in each clue to find the next lamp. The journal keeps your current clue and shows which lanterns you have lit. Lighting all three earns three relics for that character.

## De laatste overtocht

Choose **Speel het hoofdstuk** to join Reijer at the ferry ledger in Lantern Haven. The playable chapter follows Reijer, Naoufal and Ruben through the village and its waterfront. Its Dutch dialogue responds to events in the main campaign. Follow the compass and press **E** to investigate or speak. Turn the rower's bench over and inspect both clues in either order. At the wreck, the ferry bells and the final decision, click an option or press **1** or **2**. **Esc** leaves a conversation so you can return to it. Open **J → De laatste overtocht** for the clues your character has actually discovered.

Your choice changes the quay for that character. The chapter saves after each scene and is available on new and existing profiles. **Character → Kapsel** changes the hairstyle on the live model. All four hairstyles are also available during creation.

## Moonwake

Choose **Moonwake · Het getijdenlied** on the title screen to join Reijer in Lantern Haven. In the campaign, speak to Reijer or track **J → Moonwake**. Restoring Mirrorwater also draws attention to a voice in the river. Follow Reijer’s directions to the mother-of-pearl shell on the eastern bank and press **E** to enter the spirit sea. The chapter is open from level one. Characters who already rescued the mooncalf can go directly from Reijer to the reunion at the shell.

Steer with **A / D** and climb or dive with **W / S**. Use the arrow keys or right-drag to look around your glider. The view eases back toward the towers when you release it. Hold **Space** to surge through a violet squall. Pearls refill your wing energy. Approach each lantern, match its height, and answer with **E** or the left mouse button when **ROEP** appears. Bring the rescued calf back to the shell and report to Reijer. With all three shrines restored, the song opens another way to reach Nahl at the northern rift. If Nahl is already free, Reijer has a different closing conversation. Revisit the shell to hear the whales or replay the flight for a better score.

The far sky is a matte painting. The leviathan, its family, the pilot, islands, tethers, sea and reflections render live. Three synchronised music parts bring in plucked strings and percussion as you free the spirit. Below the Hoog preset the sea uses sky reflections. The crossing uses your remapped movement, jump and interact keys.

## Start your journey

1. Begin Journey, type a name, and choose **one permanent element**. There are four local character slots. Press **C** in-game, or open Character → Switch character, to create/select another bender. Each has its own permanent element, XP, skills, inventory, and discoveries. The world and story stay shared. Switching is available away from enemies and preserves health percentage, energy, and cooldowns. Your existing character is migrated automatically without losing progress. Outfit shade can be changed on the Character screen.
2. Speak to **Keeper Reijer** near the reflecting pool. Talk to **Naoufal** for the side quest.
3. Follow the paths into the four regions. Collect tablets, chests, moonleaf, and relics. Discovered locations unlock map travel.
4. Free the guardians at **Whispering Grove**, **Mirrorwater Sanctuary**, and **Cinder Gate**. Interact with each shrine after its guardian falls.
5. After restoring all three echoes, find **Nahl** in the far northern rift and free him from the corruption. Exploration can continue afterward.

The gold diamond marks your current objective on the compass and both maps. The tracker follows the story automatically. Open **J** to track a different shrine or Naoufal's request, or to return to the main story. Once you free a guardian, its marker moves to the shrine you need to restore. Open **M** and click **Mark** beside a location to set your own waypoint, including after the story ends.

The western cave hides lore and treasure; Ruben at the Air Temple exchanges **three relics for a skill point**. Ordinary spirits return after 90 seconds when no player is close. Restored guardians and the ending remain completed in that world.

## The Drowned Archive

After freeing Nahl, return to **Keeper Reijer** in Lantern Haven. His new dialogue opens the route to **The Drowned Archive** in the **M** atlas. Follow the tracker, wake the Reed, Silt and Tide bells with **E**, then face the Bellkeeper. The fight has three phases with circles, sweeping lanes and a ring with a safe center. The boss bar names each attack while the danger area fills.

The bells and completed chapter are saved with the world. If the whole party leaves or falls, the encounter resets and defeated players return to the entrance. Read the records at the western lectern after winning. Each character can claim the reward once and equip the **Archive Mantle** under **Escape → Character**.

## Sky Trails

Speak to **Ruben** at the **Temple of the Last Wind** to unlock the **Silkwing Glider** for that character. After the main story, the Sky Trails page offers a direct spirit path to Ruben. Press **Space** while airborne to deploy or fold the wing. Steer with the movement keys and hold **F** to dive. Blue updrafts give you lift.

Open **M → Sky Trails** to mark a launch pad, travel to it or check your personal records. Press **E** at the pad to start Haven Sweep, Temple Traverse or Marsh Lanterns. Fly through the lit gates in order. Press **E** again to end the run early. Your best time and medal are saved per character, and the first clear of each route earns a relic.

## Controls

| Input | Action |
| --- | --- |
| W A S D | Move relative to camera |
| ← / → | Turn the camera left or right, including while walking |
| ↑ / ↓ | Look up or down |
| Hold right mouse + move mouse | Orbit camera / aim direction |
| Mouse wheel | Zoom |
| Space | Jump, then deploy or fold your unlocked glider in the air |
| Left mouse | Light attack; third successive cast strengthens the combo |
| Q | Heavy art |
| 1 | Elemental utility / protection / dash |
| 2 | Advanced art; unlock the second Offensive skill first |
| Left Shift | Dodge with brief invulnerability |
| Tab | Focus a nearby enemy, press again to release |
| F (hold) | Block on foot / dive while gliding |
| E | Speak, gather, open treasure, restore shrine |
| H | Drink a healing tonic |
| K / I / J / M | Skills / inventory / journal / atlas |
| P | Room and companions |
| C | Switch/create characters |
| Escape | Close screen / pause menu |
| F12 | Save a PNG in `screenshots/` |
| F9 | Render a native 7680×4800 photo in tiles |
| F3 | Toggle the FPS counter |

Keyboard actions can be remapped in Settings. The HUD reads remapped combat keys. Mouse actions, C, H, P, Escape, F3, F9, and F12 are fixed. Menus pause solo simulation; multiplayer continues while menus are open.

The desktop movement and horizontal orbit follow Roblox Classic. This game uses the vertical arrows for looking up and down in both Haven and Moonwake. [Roblox default bindings](https://github.com/Roblox/creator-docs/blob/main/content/en-us/includes/default-bindings.md)

**Combat tip:** attacks aim along the camera heading. Hold right mouse to turn toward a spirit, fire from a distance, and dodge out of the glowing ground circles before they resolve. Half-health guardians add secondary hazards. Blocking and elemental wards mitigate damage; falling returns you to Haven without losing progress.

Focus keeps a spirit in view while you strafe. Turning the camera with the arrows or right-dragging releases focus. Dodge inside an attack's marked area in its last 0.32 seconds (when the danger zone flashes white) to open a 2.7-second counter window. Your next heavy art is ready immediately, costs no energy and deals 65% extra damage — and staggers the Whispering Grove guardian out of its windup. This works for all four elements and shaped boss attacks.

## Four arts

| Element | Light | Heavy | Utility | Advanced |
| --- | --- | --- | --- | --- |
| Fire | Fast ember projectile / combo | Forward flame wave | Damaging flame dash | Lightning area strike |
| Water | Slowing water projectile | Piercing ice lance | Tidal ward + self-heal | Healing rain + nearby ally heal |
| Earth | Heavy stone projectile | Radial ground slam | Long stone armor | Metal storm area strike |
| Air | Fast gale projectile | Vortex with knockback | Long evasive wind step | Large sky tempest |

Each element has its own clothing colors, accessory treatment, idle/attack choreography, projectile presentation, VFX palette, and named three-branch skill tree. Skill points improve damage, health/protection, or mobility/cooldowns. Full-body procedural animation uses two-bone IK, element-specific stances, anticipation/strike/recovery phases, three-hit fire combos, water sweeps, earth slams, air turns, articulated running, jumps, guards, hit reactions, dodge rolls, and secondary cloth motion. Cast releases run on the server after short windups and can be canceled by dodging. These are original procedural movements rather than imported mocap clips.

These are deliberately compact skill trees: three ranks in each branch, with the advanced art opening at Offense II. HP and attack damage also scale with level, up to 50.

## Multiplayer

Create your character first. Choose **Multiplayer · Samen spelen → Maak room**. Share the code shown in **P → Room & companions**, or copy it with the button. Friends select **Multiplayer · Samen spelen → Deelnemen** and paste it (Cmd/Ctrl+V).

- The host runs a 30 Hz authoritative simulation; snapshots arrive at 20 Hz, with smoothed player presentation.
- Up to **four players**, including the host. Everyone sees movement, element, HP, attacks, enemies, boss phases, and shared quest state.
- Story flags, opened chests, and restored shrines belong to the room. XP rewards go to nearby players; loot/tonics and skill choices belong to characters. Treasure is shared and opens once per world.
- On the **same LAN**, the generated room code encodes the host's local IPv4 address, TCP port, and a random room nonce. Allow Python through the host firewall if requested.
- Codes do **not** provide a public relay, matchmaking service, or NAT traversal. For friends on different networks, use a shared reachable IPv4 VPN, or forward TCP **47652** to the host and advertise its public IPv4.
- VPN/public-address hosting can be started as a dedicated server:

```sh
python main.py --server --advertise 10.8.0.2
# Alternate port:
python main.py --server --port 47653 --advertise 10.8.0.2
```

Join the server's printed code from all game clients, including the host's client. The dedicated server does not initialize Pygame or OpenGL. Stop it with Ctrl+C. Hosted worlds and known character progress persist in `saves/multiplayer_world.json`. A restarted server issues a new nonce/code.

Room codes are connection invitations, not accounts. This is trusted-friends co-op: initial character saves are local and editable, and network traffic is unencrypted. Movement, attack cooldowns, damage, skills, AI, and world changes are server-controlled after joining. This build is not a hardened public MMO service.

## Saves

JSON files are written atomically under `saves/`:

- `characters.json`: roster of up to four characters, with independent progression and inventory.
- `character.json`: active character’s permanent element, level, XP, skills, inventory, discoveries, outfit, and side quest progress.
- `world.json`: solo story state, opened objects, and defeated guardians.
- `multiplayer_world.json`: hosted world and server-known characters.
- `settings.json`: volume, mouse sensitivity, graphics preference, key bindings.
- `game.log`: runtime errors and diagnostics.

Autosaves occur about every eight seconds and on a normal exit. Back up the entire `saves` directory to move a journey. Characters return to Haven on launch; exact positions and temporary combat states are not persisted. Back up/remove `character.json` to deliberately start a different character; remove the associated world file for a fresh story. Characters keep their selected element. You can switch between four saved characters in-game; there is no destructive reset button.

## Rendering and art direction

The landscape uses a photographic HDR sky with matching directional lighting, blended grass, forest floor, snow and volcanic stone, and moving branches and grass. Curved clay tile roofs and textured timber distinguish Lantern Haven. Reflected sky, ripples and depth-based absorption color the river. Characters use sculpted head meshes and layered garments on the original animation rig. The bundled assets are documented in [material credits](assets/textures/CREDITS.md) and [model credits](assets/models/CREDITS.md).

The renderer uses actual 3D meshes and perspective, articulated characters, terrain, original procedural architecture and foliage, directional shadow mapping, shadowed volumetric height fog, animated grass, screen-space water reflections, physically based material shading, procedural cloth weave and skin surface detail, weathered plaster and roof tiles, approximate screen-space indirect light/contact occlusion, an HDR render target, bloom, depth of field, cinematic color grading, impact shake, and a Pygame-composited interface. Geometry is baked for the environment and instanced for moving objects. Fire/smoke use soft shader-driven billboards; water droplets and wind streaks use distinct shading. F9 renders a genuine 7680×4800 still from 36 3D tiles while preserving the composition. Gameplay remains 1280×800; photo export briefly pauses local presentation. Reflections are screen-space and can miss off-screen geometry; ambient and indirect lighting are approximations, with no hardware ray tracing or path-traced global illumination. World geometry and audio are generated in code. Ground and rock materials use bundled CC0 Poly Haven textures.

Visual research included [Chenyu Vale landscape references](https://www.rpgsite.net/news/15356-genshin-impact-version-44-launches-on-january-31-adding-xianyun-gaming-chenyu-vale-new-outfits-new-tech-features), [Nintendo’s Breath of the Wild GDC presentation](https://www.gdcvault.com/play/1024562/Change-and-Constant-Breaking-ConventionsInteresting), and [the Genshin development discussion](https://www.hoyolab.com/article/15499). Their art direction informed misty mountain layers, warm light, cool shadows, greenery, waterways, and temple silhouettes. This is a compact stylized indie implementation, not the production asset quality or scope of those commercial games.

## Implemented scope

A roughly 410×410-unit world with four visual regions, three NPCs, a main story, the Drowned Archive chapter, free gliding and three Sky Trails. The shell at Haven connects the campaign to Moonwake’s spirit sea. Exploration includes treasure, lore, gathering and map travel. Combat, progression, saves, audio and four-player co-op are built into the world.

## Verification

```sh
python -m unittest discover -v
python tests/moonwake_playthrough.py
python tests/camera_smoke.py
python tests/graphics_smoke.py
python tests/visual_qa.py
python tests/campaign_playthrough.py
python tests/ui_flow.py
python tests/roster_ui.py
python tests/photo_qa.py
python main.py --smoke
```

The tests cover limb lengths and continuity across all bending poses, canceled attack windups, all four light attacks, cooldowns, movement bounds, obstacle collision, jumping, guard/healing/dodge, skill point validation, level-50 cap, permanent class identity, story completion, save round trips, side quest rewards, shared chests, respawn after defeat, room codes, four simultaneous socket clients, synchronized movement/combat/HP/story, room capacity, late joining, and frozen-input neutralization. The rendered QA script captures real OpenGL frames to `screenshots/` without saving a test character. Separate-device LAN/internet play still needs testing on the intended network.

This is an unofficial fan project with an original story. Avatar and associated trademarks belong to their respective owners. No affiliation is implied.

## Animation and graphics research

Animation references: [Netflix’s official Art of Bending explanation](https://www.netflix.com/tudum/articles/what-is-bending-avatar-last-airbender?inapp=true), [Sifu’s Kung Fu and motion-capture making-of](https://www.sifugame.com/behind-the-scene), and [Bungie’s animation presentation at GDC](https://www.gdcvault.com/play/1022297/The-Art-of-First-Person). These informed original sharp fire strikes, circular water forms, planted earth movement, turning air forms, and responsive anticipation/recovery. No footage or animation data from those games or shows is bundled.

A real gameplay recording of the four classes is in `screenshots/Bending-Showcase.mp4`. Regenerate it with `python tests/record_showcase.py` (requires ffmpeg). Captures are generated by the actual renderer, not AI-rendered concept art.

Character switching is synchronized by the authoritative server in multiplayer. Returning to a character restores the server-known progress for that room, their Moonwake song, companion and best score, their hairstyle and their latest ferry and lantern checkpoints. All peers must run the same game version (this release is 1.8.1). `python main.py --characters` opens the roster directly. `python main.py --moonwake` resumes the Moonwake chapter.
