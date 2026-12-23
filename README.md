# Ragnarök

Ragnarök is a Norse flamethrower for The Killing Antidote: dark forged iron with bronze fittings, runes that glow while it
fires, a fuel cask beneath the barrel, and a wolf's head at the muzzle that breathes the flame. It is an extra weapon and
replaces none of the game's.

![A stream of flame across the skatepark](versions/0.1.0/screenshots/01-flame-across-the-skatepark.jpg)

| | |
|---|---|
| ![Firing by the container](versions/0.1.0/screenshots/02-firing-by-the-container.jpg) | ![The wolf's head close up](versions/0.1.0/screenshots/03-wolf-head-close-up.jpg) |
| ![Runes on the body and the wolf's head](versions/0.1.0/screenshots/04-runes-and-wolf-head.jpg) | ![Burning zombies at night](versions/0.1.0/screenshots/07-burning-zombies-at-night.jpg) |
| ![Inside the flame](versions/0.1.0/screenshots/05-inside-the-flame.jpg) | ![The wolf's head in the glow](versions/0.1.0/screenshots/06-wolf-head-in-the-glow.jpg) |

## In game

Needs the Blueprint Loader and AltUI 3.0.0 or later. Close the game and place `Ragnarok.pak` in `TheKillingAntidote/Mods`.
In AltUI, open Mods → Ragnarök and press **Get Ragnarök** and **Get 200 fuel**, or turn on “All items”, open the Inventory
tab and take Ragnarök and Ragnarök fuel there (one cask of fuel fills one tank, 100 units).

- Hold fire for a stream of flame: about 10 seconds per tank, reach 8 m by default. Changing tanks takes half a second while fuel is
  left.
- Zombies in the flame take damage and keep burning for a while; burning zombies can set their neighbours alight.
- Where the flame meets the ground, it keeps burning for a few seconds and leaves a scorch mark.
- Gas tanks held in the flame or standing in a ground fire for about 3 seconds start to leak and then explode, as after a shot.
- The weapon light the game mounts on its guns can be taken off and put back with the switch **Weapon light**.
- Ragnarök has its own white silhouette in the HUD, the radial weapon menu and the score list after a map.

![Ragnarök carried in the yard](versions/0.1.0/screenshots/08-carried-in-the-yard.jpg)

## Settings

AltUI → Mods → Ragnarök: whether Jodi and followers can catch fire (off by default), range, damage, burn time, spread,
fire on the ground and its time, the flame's light, the weapon light and after how many seconds gas tanks leak. Range
(3–15 m) controls the spacing and count of overlapping muzzle flames. **Reset to default** restores and saves all settings,
including the 8 m range.

![The Ragnarök page in AltUI](versions/0.1.0/screenshots/09-settings-on-the-mod-page.jpg)

The muzzle and body flames, smoke and burning sound load from the game at runtime. Each ground fire uses its own animated pool and checks for contact as soon as it forms.

## Build

Unreal 4.27 TKA mod kit with AltUI's editor stubs and the Niagara plugin enabled. Copy `config.example.sh` to `config.sh`,
adjust the paths, run `scripts/build.sh` (Blender model, editor import, Blueprint generation, cook, pak, checks).
