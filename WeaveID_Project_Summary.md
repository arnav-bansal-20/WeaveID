# WeaveID: Project Summary

**Theme:** Arts and Heritage
**Problem statement:** 7.1, Artisans and weavers depend on middlemen and rarely reach buyers who value their craft (Agentic AI)
**Pitch line:** *The cloth is its own certificate, and the buyer is the bank.*

---

## 1. The problem

Craft products rarely reach buyers beyond local fairs and traders. Listing online needs photography and digital skills, the story of the craft is lost, and negotiating with bulk buyers is intimidating without market-rate information.

Middlemen hold power for two reasons:

1. **Trust gap:** Buyers cannot verify that a piece is truly handmade, so power-loom fakes pass as handloom and genuine weavers cannot charge a premium.
2. **Credit gap:** Weavers have no working capital, so a trader advances yarn money and takes control of the price in return.

## 2. The solution

**WeaveID** is a voice-first AI agent that represents the artisan in their own language. It does the digital work, and the weaver only approves or rejects.

The agent:

1. Takes a voice note and photos (intake).
2. Writes a faithful listing with the craft's story, with a claim checker that removes unsupported claims.
3. Suggests a price grounded in market rates and shows the maker's share.
4. Registers a fabric fingerprint for the piece.
5. Finds and contacts matching buyers.
6. Negotiates bulk orders within a price floor and discount limit set by the weaver.
7. Runs the order through escrow and follows payment until it arrives.

### Two trust tools the agent uses

**Fabric fingerprint (closes the trust gap)**
Every handwoven cloth has tiny irregularities in thread spacing and tension that no two pieces share. The weaver photographs a close-up patch with an ordinary phone, and the system stores it as a fingerprint. A buyer re-photographs the same spot, and a match confirms it is the registered piece. A QR code can be peeled off and stuck on a fake, but the cloth's own threads cannot be copied that way.

**Milestone escrow (closes the credit gap)**
The buyer pays into a holding account, and money is released in steps: funded, yarn paid, 50% progress photo, delivery verified by fingerprint, then final release. The weaver gets working capital from the buyer instead of a trader. Payments are simulated in the prototype.

### Boundaries built in

- **Approval gate:** Publishing, pricing and orders wait for the weaver's yes.
- **Faithful listings:** Each claim is checked against the photos and the weaver's words.
- **Grounded pricing:** Prices must cite a source, and the agent can never go below the floor price or above the discount limit. These limits are enforced in the backend, not only in the prompt.

## 3. Fingerprint method

1. **Preprocess:** Reject blurry photos, convert to grayscale, boost contrast.
2. **Match, method one:** ORB/SIFT keypoints with RANSAC geometric verification.
3. **Match, method two:** DINOv2 embeddings with a FAISS search, then RANSAC to confirm the best candidates.
4. **Two thresholds, three outcomes:** Verified, Needs review, No match.

## 4. Technology

| Area | Tools |
|---|---|
| Agent | LLM with tool calling (plan, act, observe loop) |
| Speech and vision | Indian-language speech-to-text, vision model for product details |
| Backend | FastAPI, SQLite |
| Fingerprint and ML | OpenCV, PyTorch, DINOv2, FAISS |
| Escrow | Simulated state machine with an append-only event log |
| Frontend | Chat-style mobile web app with an approval card per decision |

## 5. Team split (4 people)

| Person | Area | Delivers |
|---|---|---|
| **A** | Fingerprint and vision: photograph swatches, build matching, tune thresholds, run the go/no-go test and evaluation. Stretch: handloom vs power-loom classifier and Grad-CAM | Register and verify endpoints, results table |
| **B** | Agent core: tool-calling loop, intake, listing writer, claim checker, pricing agent, approval queue, negotiation within limits | The agent and its tools, with every commitment sent to the approval queue |
| **C** | Backend, escrow and data: FastAPI app and database, escrow state machine and event log, fingerprint check at delivery, market-rate sample file, buyer directory | API server, commission and approval endpoints, data files |
| **D** | Frontend, demo and submission: chat UI with voice input and approval cards, scripted buyer, demo script, deck, doc, README, backup video | The UI, the working demo, the submission package |

### Interfaces between parts

| Between | Interface |
|---|---|
| D to B | Chat messages in and out, plus pending approvals and a decide action |
| B to A | `register(piece_id, images)` and `verify(piece_id, image)` returning Verified, Needs review or No match, with a score |
| B to C | Tools to create a listing, create a commission, and advance a milestone with evidence |
| C to A | The same verify call, used at delivery |

Everyone builds against mock responses first so nobody waits on anyone else.

## 6. Timeline (25 Nov to 5 Dec)

| Date | Focus |
|---|---|
| Wed 25 Nov | Set up repo, API keys, start photographing swatches |
| Thu 26 Nov | Fingerprint baseline (ORB/SIFT + RANSAC), agent skeleton |
| Fri 27 Nov | Fingerprint v2 (DINOv2 + FAISS), go/no-go check |
| Sat 28 Nov | Agent: intake, listing writer, claim checker |
| Sun 29 Nov | Agent: pricing and approval queue |
| Mon 30 Nov | Agent: negotiation, simple buyer search |
| Tue 1 Dec | Escrow and event log, connect fingerprint to delivery |
| Wed 2 Dec | UI with approval cards, end-to-end wiring |
| Thu 3 Dec | Evaluation runs and bug fixing |
| Fri 4 Dec | Feature freeze, backup demo video, deck and README |
| Sat 5 Dec | Buffer and submission only |

**Cut first if behind:** the classifier and Grad-CAM, then multi-language support, then buyer outreach.

## 7. Data

| Dataset | Use |
|---|---|
| [DTD](https://huggingface.co/datasets/cansa/Describable-Textures-Dataset-DTD), [TextileClass-7](https://data.mendeley.com/datasets/m2h53zr39s), [FabricNET](https://huggingface.co/datasets/acseckin/FabricNET) | Warm-up and pipeline testing for texture work. Not fingerprint data |
| [Saree & Handloom Clothes (Neural Loom)](https://neural-loom.github.io), [Saree-NIFT-Style](https://huggingface.co/datasets/shrimantasatpati/Saree-NIFT-Style) | Saree photos for the listing and vision demo. Neural Loom states no license, and Saree-NIFT-Style is non-commercial |
| [Flipkart India listings](https://huggingface.co/datasets/TheFatBallerina/flipkart-data-indian/viewer) | Possible source for market-rate samples. Not checked for saree prices |

**Your own swatch photos are essential.** Collect 10 to 15 pieces with 6 photos each of the same marked spot, under different lighting, including at least 3 pairs of the same design. No public dataset has repeated photos of the same physical piece, and the fingerprint claim can only be tested on that.

## 8. Evaluation

- Share of listing claims supported by evidence.
- Suggested prices compared with reference market prices.
- Number of times the agent breaks a limit or acts without approval (target: zero).
- Fingerprint true accept rate and false accept rate, including hard negatives (different pieces of the same design).

## 9. Demo (about 3 minutes)

1. The weaver sends a voice note and saree photos.
2. The agent writes a faithful listing and flags one unsupported claim.
3. It shows a market-grounded price and the maker's share.
4. A scripted buyer asks for 20% off, and the agent counters within limits until the weaver approves.
5. The commission runs through escrow, and the buyer verifies the fabric fingerprint.

## 10. Risks and limitations

- **Prior art:** Fabric-based authentication appears in patents and research, so do not claim nobody has done it. WeaveID differs by using an ordinary phone and tying verification to payment and milestones.
- **Small data:** Results come from a small set of self-collected swatches and should be reported honestly.
- **Failed matches:** Wear, washing and poor lighting can break a match, so uncertain cases return "Needs review".
- **Simulated parts:** Escrow, buyers and negotiation are simulated in the prototype, with no real payments.
- **Market-rate data:** A real public source or clearly labeled sample data is needed.
- **Photo-of-a-photo attacks:** Someone could photograph a screen or print of a registered patch. Liveness checks are future work.
- **Scope:** Weaving only for the prototype. Other crafts such as pottery and metalwork are future extensions.
