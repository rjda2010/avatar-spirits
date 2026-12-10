# Verification

## Desktop movement and camera

All 65 unit and local-network tests passed. A real game window received native macOS key events for turning on the spot, walking while turning, looking up and stopping on release. The SDL camera run also checked diagonal speed, remapped controls in the simulation's input path, menu and focus handling, and independent flight-camera input. The full Moonwake playthrough cleared three towers and returned to Haven with eight pearls.

## Version 1.6.0 · Het getijdenlied

All 63 unit and local-network tests passed. Two SDL playthroughs on Apple M2 followed Sena’s directions, reached the shell on foot, watched the reunion and returned to her. A new air character flew through all three towers, gathered eight pearls and saved a 1440-point flight. A temporary copy of a completed campaign with the mooncalf reached the reunion directly and retained its 1330-point record. The original character, roster and world files had identical SHA-256 checksums before and after the tests.

The simulation tests covered an interrupted flight, a second player moving during a flight, serialization of the pilot’s view and the song ending at the northern rift. The ending requires all three shrine echoes and awards the campaign reward once.

## Version 1.5.0 · De laatste overtocht

All 60 unit and local-network tests passed on the Apple M2. Two real-window playthroughs walked all seven checkpoints using the normal movement and interaction paths. A new character chose the night ferry. A temporary copy of the completed campaign received Sena’s alternate opening and chose the memorial lights. Both runs inspected the bench, sounded the bells, viewed the memory and revisited the restored quay after saving. The two clues were collected in opposite orders. The tests covered leaving and reopening the investigation and both skipping and watching the full river scene.

The existing SDL menu test created a character, learned a skill and joined a local room. The Moonwake playthrough finished the flight with eight pearls, returned to the same campaign, exercised focus and counterstrike, and reloaded the companion. The main campaign simulation reached Nahl’s ending, with all three shrines restored and zero defeats.

## Version 1.4.0 · Moonwake

All 51 unit and local-network tests passed on the Apple M2 Mac. The SDL playthrough entered through the title screen, created an air character in a temporary save, paused and resumed, released three tethers, collected eight pearls and earned 1,440 points. It returned to the campaign, rendered the companion, reloaded the reward from disk and exercised the focus and counterstrike controls. The campaign frame rendered with spatial culling matched the reference frame drawn with all scenery.

The existing menu integration also exercised the settings, character creation, skills, save/load and joining a local room. A [19-second gameplay clip with the original score](screenshots/Moonwake%20-%20eerste%20vlucht.mp4) shows the opening and the first tether.

## 2026-11-11

Environment: macOS, Apple M2, Python 3.13.7, pygame-ce 2.5.8 / SDL 2.32.10, ModernGL 5.13.0, NumPy 2.5.4, Pillow 13.0.0. All project Python sources also parse with Python 3.11 grammar.

- **20 automated tests passed.** Coverage includes all four light/heavy/utility arts, cooldowns, advanced-art gating, cancelable windups, progression and skill spending, obstacle/world collision, jumping, blocking, healing, dodging, defeat/return, repeatable spirit respawns, shared story/treasure, malformed profile/input rejection, and animation limb lengths/continuity.
- **Four real TCP clients passed.** Movement, attacks, health, shared quest flags, late joining, four-player room capacity, disconnection, and stale-input neutralization were checked against a running authoritative server.
- **Full campaign completed with each element.** The headless bot uses ordinary movement, guard, attacks, tonics, and skill commands to reach all three shrines and the final ending, without forcing damage or teleporting. Each run reached level 9 without a defeat. This verifies reachability and combat completion; it is not a difficulty/balance or human usability study.
- **SDL UI integration passed.** Real mouse/key events verified character creation and permanent water selection, skill learning, save/reload, joining and leaving a room, and switching graphics settings. Opening Settings before creating a character does not save a preview character. Test data used a temporary save directory.
- **Actual OpenGL frames inspected.** Menu, four-element selection, Haven gameplay, skills, map, settings, and guardian combat were rendered and captured. Latest isolated 1280×800 QA measured about 55–59 render FPS in gameplay/interface scenes after shader warmup. Startup/menu warmup was slower. These are short smoke measurements, not a long-session benchmark or guarantee for other machines.
- **8K still export passed.** `Lantern-Haven-8K.png` is 7680×4800, rendered from 36 3D frustum tiles. The HUD is scaled from its native game surface. Export is distinct from real-time gameplay resolution.
- **Animation showcase encoded and inspected.** `Bending-Showcase.mp4` is a 16-second, 1280×800 H.264/AAC recording made directly from the actual game renderer, showing four elemental characters and attacks. No generated concept imagery is substituted for gameplay.
- **Normal launcher smoke passed.** `python main.py --smoke` initialized the Apple M2 OpenGL renderer, ran the application loop, and exited without an exception.

Not yet verified: play across separate physical computers or an internet/VPN connection; Windows/Linux runtime behavior; long sessions; controller support (not implemented). Public relay/NAT traversal, hardware ray tracing, path-traced GI, production mocap, and AAA sculpted assets are not implemented. Reflections and indirect lighting are screen-space approximations. See README for the complete implemented scope and multiplayer connectivity requirements.

## Camera correction

Corrected the screen-right movement basis and mouse yaw sign, normalized diagonal input before network validation, switched orbit input to once-per-frame SDL relative mouse deltas, and released capture on menus/focus loss. Follow/zoom now use exponential damping; camera boom collision covers terrain, trunks, rocks, and village walls/roof volumes. Fast travel snaps the follow target, and combat uses a stable FOV with reduced shake.

27 unit/network/gameplay/camera tests passed. Additional SDL/OpenGL camera smoke checks passed for mouse capture, rotation, focus/menu release, and rendered village/wall scenes. Existing character/world saves were not modified by these tests.

## Version 1.1 — character roster

Added four saved character slots, C / Character → Switch character, in-world creation/selection, and multiplayer switching with server-authoritative progress restoration. Existing single-character saves migrate without changing the original character. Position, shared world/story, health percentage, energy, and cooldowns survive a switch; character progression/inventory stay separate. Switching is rejected while down, near hostile spirits, or to an identity already in the room.

32 unit/network/gameplay/camera/roster tests passed. A rendered SDL integration test also verified creating a second element, switching both ways, independent disk saves, canceling creation, main-menu selection, and live multiplayer acknowledgement through the actual game state machine. Saves used a temporary directory. A macOS VSync display-link stall encountered during visual QA was avoided by using the existing 60 FPS game clock rather than driver VSync on macOS.
