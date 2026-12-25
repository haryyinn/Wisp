# PROJECT HANDOFF DOCUMENT
# Private Desktop AI Assistant & Living Creature Companion

**Project codename:** Tumbri Companion System  
**Product name:** To be decided  
**Primary platform:** macOS  
**Future platform:** Windows  
**Development environment:** Claude Code  
**Document purpose:** Product specification, character design reference, UI/UX requirements and implementation roadmap.

---

# 1. PROJECT OVERVIEW

## 1.1 What we are building

We are building a private, locally operated desktop AI assistant that functions as a second brain on the user's computer.

The assistant should feel like a personal companion that lives on the desktop, rather than another chatbot window.

The AI handles the actual work: answering questions, performing calculations, finding files, managing documents and executing approved operations.

A separate animated creature companion represents the assistant visually. It lives on the desktop, moves around, reacts to activity, develops a personality and evolves as the user works with the assistant.

The experience should combine:

- The utility of a personal AI assistant such as Jarvis.
- The emotional attachment and progression system of Pokémon.
- The accessibility and approachability of a desktop pet.
- The privacy and offline functionality of a locally hosted AI.

The long-term ambition is to create a product where users can select different original creature companions, customise them, develop relationships with them and unlock evolutionary stages through genuine usage.

## 1.2 Core product philosophy

There are two separate experiences:

**The AI assistant**
- Professional.
- Reliable.
- Privacy-focused.
- Functional.
- Predictable.
- Safe.

**The creature companion**
- Playful.
- Expressive.
- Animated.
- Interactive.
- Customisable.
- Capable of evolving.

The creature must never interfere with the assistant's actual functionality.

The companion is a visual representation of the assistant, not an independent AI agent with permission to execute operations.

---

# 2. EXISTING APPLICATION — IMPORTANT

The application is NOT being built from scratch.

A working application already exists.

Claude must inspect the existing repository and understand its implementation before changing anything.

## 2.1 Existing technology stack

| Component | Technology |
|---|---|
| Application backend | Python |
| Desktop window | pywebview |
| Frontend | HTML, CSS, JavaScript |
| Database | SQLite |
| AI model | Inkling, locally operated |
| Operating system | macOS |
| AI operation | Offline/local inference |

A transparent floating desktop window has already been tested successfully on the Mac.

**Do not replace pywebview with Tauri, Electron or another desktop framework.**

Do not introduce React, Vue, Angular or other frontend frameworks.

Continue using the existing technology stack unless a genuine technical limitation is identified and discussed first.

## 2.2 Features already implemented

The application currently supports:

### AI functionality
- Chatting with the local AI.
- Answering questions.
- Exact mathematical calculations.
- Quick and Think modes.
- Offline model operation.

### File functionality
- Finding files.
- Reading files.
- Opening files.
- Accessing explicitly permitted folders.
- Creating files.
- Editing files.
- Moving files.
- Trashing files.

### Computer operations
- Opening applications.
- Running commands inside a restricted sandbox.
- Requiring explicit user approval before executing operations.

### Interface functionality
- Chat window.
- Saved conversations.
- Conversation search.
- Light and dark modes.
- Activity history.
- Approval cards.

These features must continue working.

The companion system is an additional feature, not a replacement for the existing assistant.

---

# 3. THE COMPANION SYSTEM

## 3.1 Fundamental concept

The creature should be a living object on the desktop.

It must NOT be confined to:
- A circular profile picture.
- A small avatar.
- A fixed widget inside the chat window.
- A static image in the corner of the screen.

Instead, it should appear as a complete animated character with its own transparent floating desktop window.

The user should feel that the creature actually lives on their computer.

## 3.2 Desktop behaviour

The companion must:

1. Float independently of the main application window.
2. Have a transparent background.
3. Be movable anywhere on the desktop.
4. Support adjustable size.
5. Remain visible while the user works in other applications, subject to user settings.
6. Support idle animations.
7. React to assistant activity.
8. Have selectable character species.
9. Support evolution.
10. Have a way to return to its lantern/home object.

The character should not be restricted to the bottom-left corner.

The user should be able to drag it anywhere on the desktop.

## 3.3 Resizing

The companion should support multiple sizes.

Suggested initial size presets:

- Small.
- Medium.
- Large.
- Extra large.

The user should also be able to resize it freely within sensible limits.

Resizing must preserve:
- Character proportions.
- Animation quality.
- Transparency.
- Interaction areas.

The character should never become stretched or distorted.

## 3.4 Movement

The companion should support:

- Dragging with the mouse.
- Repositioning anywhere on the screen.
- Remembering its previous position.
- Optional idle movement.
- Optional gentle reactions to cursor proximity.

Movement must feel natural.

Do not make the creature constantly move around or obstruct the user's work.

A stationary companion should remain the default behaviour, with subtle idle animations.

---

# 4. APPROVED STARTER TRIO

The first three creatures have been approved.

The attached image is the official visual reference for the starter designs.

Do not redesign these characters from scratch.

The goal is to preserve their visual identity while developing complete animation-ready assets.

## 4.1 Tumbri — Grass starter

**Personality:** Curious, nurturing, thoughtful and helpful.

Defining characteristics:
- Teal-green body.
- Cream-coloured face and underside.
- Large leaf-shaped ears.
- Large fluffy tail.
- Amber glowing lantern orb.
- Forest-inspired details.

Tumbri should look friendly and approachable.

Its design should be soft and rounded, with the aesthetics of classic Japanese creature-collection anime.

It must not look aggressive or intimidating.

## 4.2 Pyrel — Fire starter

**Personality:** Energetic, cheerful, enthusiastic and encouraging.

Defining characteristics:
- Orange-red body.
- Yellow-orange flame crest.
- Fire-inspired tail.
- Cream-coloured face and underside.
- Expressive eyes.

Pyrel should feel energetic without appearing aggressive.

## 4.3 Aqualin — Water starter

**Personality:** Calm, playful, dependable and friendly.

Defining characteristics:
- Blue body.
- Light-blue aquatic features.
- Fin-inspired ears.
- Distinctive aquatic tail.
- Cream-coloured face and underside.

Aqualin should feel relaxed, intelligent and playful.

## 4.4 Character selection

The user must be able to select their companion.

The initial selection screen should offer:

- Tumbri.
- Pyrel.
- Aqualin.

Each creature should have a preview and a short personality description.

Selection should determine which creature appears on the desktop.

The application should remember the selected creature between sessions.

Future updates can introduce additional creature families.

---

# 5. TUMBRI — APPROVED EVOLUTION SYSTEM

Tumbri is the first creature family being developed in detail.

The attached design board establishes its five-stage progression.

The following names, levels and lantern counts are the current design specification.

| Stage | Name | Unlock level | Lantern orbs |
|---|---|---:|---:|
| 1 | Tumbri | 1 | 1 |
| 2 | Sylvi | 5 | 1 |
| 3 | Verdel | 12 | 1 |
| 4 | Groveil | 22 | 2 |
| 5 | Elaris | 36 | 3 |

These are the intended evolution thresholds.

## 5.1 Tumbri — Level 1

The original starter.

Characteristics:
- Small quadrupedal body.
- Leaf-shaped ears.
- Large fluffy tail.
- One amber lantern orb.
- Curious facial expression.

This is the approved starting character.

Preserve its identity and proportions.

## 5.2 Sylvi — Level 5

The first evolution.

Characteristics:
- Slightly larger body.
- More developed leaf ears.
- Fuller fluffy tail.
- More expressive face.
- One amber lantern orb.

Sylvi should look like a more confident and playful Tumbri.

It should still be recognisably the same species.

## 5.3 Verdel — Level 12

The third stage.

Characteristics:
- More developed body.
- Leaf mantle.
- Small forest flowers.
- More mature proportions.
- One amber lantern orb.

Verdel should look helpful, clever and cheerful.

## 5.4 Groveil — Level 22

The fourth stage.

Characteristics:
- Larger, mature body.
- More developed foliage.
- Fuller tail.
- More elaborate leaf features.
- Two amber lantern orbs.
- More composed posture.

Groveil should feel dependable and intelligent.

## 5.5 Elaris — Level 36

The final evolution.

Characteristics:
- Elegant, mature body.
- Distinctive flowing fluffy tail.
- Developed leaf-shaped ears.
- Forest-inspired mantle.
- Subtle golden nature markings.
- Three amber lantern orbs.

Elaris should feel wise, calm and protective.

The final evolution should be impressive because of its elegance and character design, not because it looks aggressive.

---

# 6. THE LANTERN ORB SYSTEM

The lantern is one of the most important elements of the creature design.

It represents the companion's life and its connection to the assistant.

It is not merely a decorative accessory.

## 6.1 Evolution progression

The number of orbs must follow this exact progression:

- Tumbri: 1 orb.
- Sylvi: 1 orb.
- Verdel: 1 orb.
- Groveil: 2 orbs.
- Elaris: 3 orbs.

The second orb appears at Groveil.

The third orb appears at Elaris.

Do not add more orbs to the earlier evolutions.

The orbs should grow organically from a branching plant-like structure.

They must look like natural biological features of the creature.

## 6.2 Lantern status behaviour

The lantern brightness should communicate what the assistant is doing.

| Assistant status | Lantern behaviour |
|---|---|
| Asleep | Dim, soft amber glow |
| Waking up | Gradually brightens |
| Ready | Steady warm glow |
| Thinking | Gentle pulsing |
| Writing | Soft rhythmic glow |
| Working | Brighter illumination |
| Waiting for you | Slow, subtle pulse |

The lantern must not flash excessively.

Animations should remain comfortable for long desktop sessions.

## 6.3 Lantern/home interaction

The creature has a home object represented by its lantern.

The user should be able to interact with this object to recall the creature.

The lantern can have the following states:

1. Closed.
2. Opening.
3. Glowing.
4. Creature emerging.
5. Creature returning home.

The lantern should eventually have a recall animation.

The user should also be able to hide or dismiss the companion without closing the entire assistant.

The companion must never independently execute application operations.

---

# 7. EXPERIENCE AND EVOLUTION MECHANISM

The creatures should evolve as the user genuinely uses the assistant.

This is a progression system, not a combat system.

There are no battles, attacks, opponents or damage mechanics.

## 7.1 Experience points

The companion earns experience when the assistant completes meaningful work.

Potential XP-generating activities:

| Activity | Experience principle |
|---|---|
| Completing an assistant task | Earn XP |
| Completing a file operation | Earn XP |
| Completing a research task | Earn XP |
| Successfully solving a complex request | Earn XP |
| Completing a multi-step workflow | Earn XP |

The exact XP values should be configurable.

Avoid rewarding every message equally, as this would encourage unnecessary interactions and XP farming.

Only successful, meaningful work should count.

Cancelled or failed tasks should not receive completion XP.

## 7.2 Evolution

Evolution occurs when the creature reaches the relevant level threshold.

Evolution should:

1. Trigger a special visual animation.
2. Temporarily highlight the creature.
3. Show the new evolution.
4. Update the character's assets.
5. Update the evolution status.
6. Preserve accumulated experience.

Evolution must not interrupt an active assistant task.

It should be possible to dismiss the evolution animation and continue working.

## 7.3 Persistence

Save the following in SQLite:

- Selected creature.
- Current evolution.
- Current level.
- Total XP.
- XP progress towards the next level.
- Evolution history.
- Companion preferences.

Progress must survive application restarts.

---

# 8. CHARACTER ANIMATION SYSTEM

The creatures should have personality.

Static images are not sufficient for the final experience.

The first implementation can use 2D sprites and frame-based animation.

## 8.1 Required animations

Every creature should eventually have the following animations:

| Animation | Behaviour |
|---|---|
| Idle | Gentle breathing and subtle movement |
| Sleeping | Eyes closed, relaxed posture |
| Waking | Slowly opens eyes and stretches |
| Ready | Alert and attentive |
| Thinking | Looks upward or to the side |
| Listening | Turns towards the user |
| Working | Focused expression |
| Happy | Smiles and celebrates |
| Waiting | Calmly waits for the user |
| Walking | Natural movement cycle |
| Jumping | Short playful jump |
| Reacting | Responds to interaction |
| Evolution | Special transformation sequence |
| Returning home | Enters the lantern |

The creature must transition smoothly between states.

For example:

Ready → Thinking → Working → Happy → Ready.

## 8.2 Animation style

Use classic Japanese creature-collection anime aesthetics.

Requirements:
- Hand-drawn appearance.
- Clean, consistent outlines.
- Flat cel shading.
- Expressive facial features.
- Soft colours.
- Rounded anatomy.
- Minimal gradients.
- Consistent proportions.

Avoid:
- Generic AI-generated fantasy art.
- Hyper-realistic rendering.
- Excessive decorative detail.
- Aggressive monster anatomy.
- Constant bouncing.
- Unnatural movement.

The creatures should feel as though they belong in an animated series.

## 8.3 Animation assets

The long-term asset requirements include:

- Individual transparent PNG frames.
- Animation spritesheets.
- Idle loops.
- Walking cycles.
- Expression sheets.
- Evolution animation frames.

All assets must be stored locally.

No runtime image generation or external image downloads.

---

# 9. DESKTOP COMPANION INTERFACE

The companion should have its own transparent floating window.

The existing pywebview implementation should be reused where possible.

## 9.1 Window requirements

- Transparent background.
- No visible operating-system window border where supported.
- Always-on-top option.
- Movable.
- Resizable.
- Independent of the main chat window.
- Remembers position.
- Supports multiple screen resolutions.

The creature should not be surrounded by a permanent circular frame.

The complete character must be visible.

## 9.2 Interaction

The user should be able to:

- Drag the creature.
- Resize it.
- Click it to interact.
- Select different expressions where appropriate.
- Recall it to its lantern.
- Hide it.
- Open the main assistant window through an appropriate interaction.

Do not make ordinary clicking trigger dangerous or destructive actions.

The creature must never act as an approval button.

## 9.3 Main assistant window

Preserve the existing chat interface.

The main application should remain professional and readable.

Existing requirements:

- Desktop target: 1040 × 720.
- Minimum usable size: 680 × 460.
- Light mode.
- Dark mode.
- Saved conversations.
- Search.
- Quick / Think switch.
- Send / Stop behaviour.
- Activity.
- Folder permissions.
- Approval cards.

The companion should not dominate the chat window.

---

# 10. SAFETY AND APPROVAL SYSTEM

This is a critical requirement.

The assistant can interact with the user's computer, so permissions must remain strict.

## 10.1 Approval cards

Before performing an operation that requires permission, the assistant must display an approval card.

The card must show:
- The exact requested action.
- The target file, folder, application or command.
- Relevant operation details.
- One approval button.
- One "Don't" button.

The card must be professional and unambiguous.

## 10.2 Separation of responsibilities

The creature is purely visual.

It must NEVER:

- Approve an operation.
- Execute a command.
- Confirm a file deletion.
- Change permissions.
- Bypass an approval.
- Simulate user consent.

The user must explicitly interact with the approval card.

The companion can react visually to the result after an operation is completed.

For example:

- Operation approved: happy animation.
- Operation rejected: gentle acknowledgement.
- Operation completed: brief celebration.
- Operation failed: concerned or waiting expression.

Never use the creature as the approval mechanism.

---

# 11. APPLICATION STATUS SYSTEM

The creature must reflect the assistant's actual status.

The available statuses are:

| Status | Description |
|---|---|
| Asleep | Assistant inactive |
| Waking up | Local model starting |
| Ready | Ready to receive requests |
| Thinking | Processing a request |
| Writing | Generating a response |
| Working | Performing an approved operation |
| Waiting for you | Requires user input or approval |

The frontend should receive status changes from the existing application.

Do not independently guess what the assistant is doing based on elapsed time.

The companion's animations and lantern behaviour must reflect the real backend state.

---

# 12. LIGHT AND DARK MODE

All companion assets must work against both light and dark backgrounds.

The character artwork should have transparent backgrounds.

Avoid white rectangular image backgrounds.

The companion must remain visually distinguishable on:

- Bright wallpapers.
- Dark wallpapers.
- Solid backgrounds.
- Desktop applications.
- Different display resolutions.

Use subtle shadows or carefully designed outlines where necessary.

Do not add a large background circle simply to improve visibility.

---

# 13. ASSET MANAGEMENT

The application must operate completely offline.

All artwork, fonts and animation assets must be stored locally.

## 13.1 Asset requirements

For each creature and evolution, maintain:

- Character identifier.
- Evolution identifier.
- Transparent artwork.
- Animation frames.
- Expression assets.
- Preview thumbnail.
- Lantern assets.

Suggested asset naming convention:

```text
assets/
  companions/
    tumbri/
      stage_01_tumbri/
        idle/
        walk/
        sleep/
        happy/
        thinking/
        listening/
        working/
        evolution/
        expressions/
        reference/
      stage_02_sylvi/
      stage_03_verdel/
      stage_04_groveil/
      stage_05_elaris/

    pyrel/
      ...

    aqualin/
      ...
    
  lantern/
    closed/
    opening/
    glowing/
    recall/
    
  ui/
    icons/
    fonts/
```

This is a suggested organisation. Adapt it to the existing repository rather than reorganising working code unnecessarily.

## 13.2 Important artwork distinction

The attached Tumbri evolution board is a DESIGN REFERENCE.

It is not a production spritesheet.

Do not simply crop the characters from the entire infographic and use those crops as final animation assets.

The individual creatures need to be generated or illustrated as separate, clean transparent assets.

Maintain consistent anatomy across every stage.

---

# 14. FUTURE FEATURES

These features are part of the product roadmap, but they should not delay the first working companion.

## 14.1 Assistant features

- Tasks.
- Reminders.
- Calendar.
- Morning briefing.
- Email sorting.
- Importing previous Claude conversations.
- Importing previous ChatGPT conversations.

## 14.2 Companion features

- Additional original creature families.
- Additional evolution families.
- Customisation.
- Accessories.
- Different idle animations.
- Additional interaction animations.
- Companion personalities.
- Unlockable cosmetic items.

## 14.3 Commercial possibilities

The long-term intention is to potentially commercialise the companion system.

Possible monetisation:

- Free starter creatures.
- Premium original creature families.
- Cosmetic packs.
- Animation packs.
- Additional customisation options.

The underlying assistant should remain useful without requiring a subscription.

Design the companion system so new creatures and evolution families can be added without rewriting the core assistant.

Do not implement payment infrastructure at this stage.

---

# 15. DEVELOPMENT ROADMAP

Development should be incremental.

Do not attempt to build the entire companion system in one step.

## PHASE 1 — Companion infrastructure

**Priority: Immediate**

Build the functional foundation.

Requirements:

1. Create or reuse the transparent floating companion window.
2. Load a temporary Tumbri image.
3. Implement drag-and-drop movement.
4. Implement adjustable size.
5. Remember the companion's position.
6. Support hiding and showing.
7. Implement basic idle animation.
8. Connect the companion to application status.
9. Preserve the existing chat window.
10. Test on macOS.

**Deliverable:** A working floating Tumbri on the desktop.

## PHASE 2 — Starter selection

Implement:

1. Character selection screen.
2. Tumbri preview.
3. Pyrel preview.
4. Aqualin preview.
5. Character persistence.
6. Character switching.

**Deliverable:** Users can select and change their desktop companion.

## PHASE 3 — Character asset production

Create production-ready artwork for Tumbri.

Start with:
- Tumbri.
- Sylvi.
- Verdel.
- Groveil.
- Elaris.

Produce consistent front, side and back references.

Then create the animation assets.

**Deliverable:** Complete initial Tumbri evolution asset library.

## PHASE 4 — XP and evolution

Implement:

1. XP tracking.
2. XP rewards for completed work.
3. Level thresholds.
4. Evolution triggers.
5. Evolution animations.
6. Persistence in SQLite.
7. Evolution history.

**Deliverable:** Tumbri can genuinely level up and evolve.

## PHASE 5 — Companion behaviour

Implement:

- Idle behaviour.
- Status reactions.
- Mouse interaction.
- Sleeping and waking.
- Walking.
- Happy animations.
- Listening.
- Thinking.
- Working.
- Lantern recall.

**Deliverable:** Tumbri feels like a living desktop companion.

## PHASE 6 — Other creature families

Develop Pyrel and Aqualin using the same system.

Each will have its own evolution family, artwork and animations.

**Deliverable:** Three complete selectable starter families.

## PHASE 7 — Product polish

- Performance optimisation.
- Memory usage.
- Multi-monitor support.
- Window positioning.
- Accessibility.
- Animation controls.
- Settings.
- macOS packaging.
- Testing and bug fixes.

Windows compatibility is a later project.

---

# 16. TECHNICAL AND PERFORMANCE REQUIREMENTS

The companion must not unnecessarily consume system resources.

It should remain lightweight because the AI model is already running locally.

Priorities:

- Efficient sprite rendering.
- No unnecessary background processing.
- No excessive animation loops.
- Pause or reduce animation when appropriate.
- Avoid unnecessary database writes.
- Avoid excessive CPU and memory usage.
- No network dependency.
- No external asset loading.

The companion must not slow down the assistant.

The existing application should continue operating even if the companion window fails.

The assistant and companion should fail independently.

---

# 17. IMPLEMENTATION RULES FOR CLAUDE

These rules are mandatory.

1. Inspect the existing codebase before making changes.
2. Understand the existing Python, pywebview, HTML, CSS, JavaScript and SQLite implementation.
3. Do not rebuild the application.
4. Do not replace working features.
5. Do not introduce unnecessary frameworks.
6. Do not change the local AI model.
7. Do not introduce cloud dependencies.
8. Do not make external network requests for artwork.
9. Do not use remote fonts.
10. Do not hardcode companion status independently of the backend.
11. Keep the companion visually separate from approval functionality.
12. Make features modular and maintainable.
13. Preserve existing application data.
14. Test every feature before moving to the next phase.
15. Explain significant code changes.
16. Maintain a development log and update the project documentation.

If an existing implementation conflicts with this document, inspect the conflict and explain it before making a major architectural change.

Do not assume that every suggested directory or component needs to be created from scratch.

---

# 18. FIRST TASK FOR CLAUDE

Do not begin by implementing all seven phases.

Start by understanding the existing application.

### Step 1 — Repository inspection

Inspect:
- Project directory structure.
- Python entry point.
- pywebview configuration.
- Existing transparent window implementation.
- Frontend structure.
- SQLite database.
- AI model integration.
- Status communication.
- Existing approval system.

Identify which components can be reused.

### Step 2 — Technical assessment

Report:

1. How the existing application works.
2. How the floating transparent window is currently implemented.
3. How to integrate a companion without disrupting the chat interface.
4. How to connect the creature to backend status.
5. How to implement movement and resizing.
6. How to organise character assets.
7. What existing files need modification.
8. What new files are actually necessary.

### Step 3 — Implementation plan

Provide a concise implementation plan for Phase 1.

Identify potential technical limitations before coding.

### Step 4 — Begin Phase 1

Once the inspection and plan are complete, implement the first working desktop companion using a temporary Tumbri image.

Do not wait for the complete animation library.

Use a temporary local asset until the final character artwork is ready.

### Step 5 — Validate

Test:

- Transparent window rendering.
- Desktop movement.
- Resizing.
- Position persistence.
- Show/hide.
- Idle animation.
- Light and dark wallpaper compatibility.
- Main application stability.

Only proceed to Phase 2 after Phase 1 works.

---

# 19. DEFINITION OF SUCCESS

The first successful milestone is not a complete Pokémon-like game.

It is a functioning desktop AI assistant with a living creature on the desktop.

A user should be able to:

1. Open the assistant.
2. See Tumbri appear.
3. Move Tumbri anywhere on the desktop.
4. Resize Tumbri.
5. Chat with the local AI.
6. See Tumbri react to the assistant's status.
7. Complete a task and earn experience.
8. Eventually evolve Tumbri.
9. Close or hide the companion without losing assistant functionality.

The experience should feel natural, polished and delightful.

The creature should feel like it belongs on the user's computer.

---

# 20. FINAL INSTRUCTION

Treat this as an existing product entering its next development phase.

We are not building a Pokémon clone, a game, or a chatbot with a mascot.

We are building a private desktop AI assistant with an original, collectible, evolving companion system.

The creature designs are original intellectual property and must be developed consistently.

The attached image titled **Tumbri Line Evolution Design Board** is the primary visual reference for Tumbri.

Preserve the approved designs.

Start with Phase 1, inspect the repository, explain your approach and then implement the working floating companion.

**Do not rush. Prioritise a reliable foundation, polished character presentation and clean integration with the existing assistant.**
