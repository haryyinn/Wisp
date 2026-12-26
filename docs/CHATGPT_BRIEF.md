# Reply to ChatGPT

Paste everything below the line into ChatGPT, and attach `companion-chooser.png`, `tumbri-statuses.png` and `companion-animations.gif`.

---

Thanks for the three boards. Phases 1 and 2 are built and working on the Mac, and so are the wake-up scenes and the berry game from your last brief, for stage 1 of all three creatures. The first picture shows the finished "choose your companion" screen with Tumbri, Pyrel and Aqualin. The second shows how one creature looks in each status. Please keep to the points below from now on.

**What exists now**
- You choose Tumbri, Pyrel or Aqualin on the first launch and can change it at any time.
- The creature floats on the desktop in its own see-through window. It can be dragged, resized from 80 to 420 points, hidden and shown, and its place is remembered.
- It shows the assistant's seven real statuses through its face and its light: Tumbri's lantern orb, Pyrel's flame tail and Aqualin's tail fin.
- Clicking it opens a speech bubble over its head to talk in. Stroking it up and down pets it. Clicked while asleep, Tumbri leaps and shakes off leaves, Pyrel gets sooty and wipes its face, and Aqualin slips and slides.
- While it works, Tumbri drops leaves, Pyrel gives off embers and Aqualin gives off bubbles. `companion-animations.gif` shows every movement.
- A berry in the menu bar can be thrown anywhere on the desktop. Tumbri travels inside a leaf cyclone, Pyrel in a flame dash and Aqualin on a stream of water, then each eats it and is happy. `companion-travel.gif` shows all three.
- You can talk to it. It lifts its ears and tilts its head while it listens, and its mouth moves while it speaks.
- It cannot approve anything, and it moves behind the chat while an approval card is showing. Since 26 December a card appears only for ideas that did not come from the user, or for everything if they switch that on.
- After "Hey Wisp" the user talks with it directly: a small bubble shows the latest words, and no chat window opens.
- The code stays as it is: Python, pywebview, plain HTML, CSS and SQLite. No new code or architecture is needed from you, only designs.

**Artwork the app needs**
The app does not use PNG frames or spritesheets. Each creature is one drawing in layers (tail, body, near legs, far legs, one raised front paw, head, ears, light, eyes, mouths), and the app moves the layers. This stays sharp at every size and is light on the processor. Claude redraws the layers from your reference images, so please produce clean references and no animation frames.

For each stage, one image:
- Transparent PNG, at least 1500 pixels tall, with no scenery, text, labels or shadow
- Standing, facing right at a three-quarter angle, the same pose as in the attached pictures
- Mouth open and eyes open; ears, tail and light not hidden behind each other
- Next to it, the same creature with one front paw raised to its mouth, for holding the berry
- Flat cel shading, even dark outlines, and the board's colours

**Stages 2 to 5 of the berry game are waiting for these pictures.** The boards show them small, overlapping and with labels, so their layers cannot be drawn accurately.

**Please make, in this order**
1. Separate references for Tumbri's stages 2 to 5.
2. The lantern: closed, open and glowing. It should not look like a ball that splits in half.
3. Separate references for stages 2 to 5 of Pyrel, then of Aqualin.

**Names**
Three stage names are too close to existing Pokémon of the same type. Please suggest five replacements for each:
- "Groveil" (forest, level 22) is close to Grovyle.
- "Flaren" (fire, level 5) is close to Flareon.
- "Tideon" (water, level 12) ends like Vaporeon.

Please also suggest ten names for the product itself.

Everything must be original: no Pokémon, Khan Academy or other existing characters, names, balls or lookalikes.
