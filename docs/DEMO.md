# A 90-second demo

**Opening line**  
“When Dadi says ‘thoda sa’, a transcript tells you what she said. The useful part is how she tilts the pan.”

## Record a clip that shows the difference

Film a consenting cook from above in steady light. Keep the hand, spoon and pan in view. Capture the voice and the action together. A 20–40 second excerpt is enough. For example, let the cook describe when the carrots are ready for milk, show the strands bending, then add the milk. Do not present an edited excerpt as the complete cooking time.

Prepare the speech model in advance with `python launch.py --prepare`. Test your actual clip in the same browser. Keep the first reviewed draft in My cookbook and the video on disk. A freshly uploaded video starts a separate draft.

| Time | Action |
| --- | --- |
| 0–15 seconds | Play the cook’s phrase. Ask how much “a little” means. |
| 15–30 seconds | Upload the clip, choose the spoken language and start the draft. If it needs time, open the earlier draft and say it was prepared in advance. |
| 30–55 seconds | Pick a step. Replay at half speed and compare the frames. Point out the difference between speech timing, motion and a caption match. |
| 55–75 seconds | Pin the correct frame. Add a cue such as “The strands bend and no juice pools behind the spoon.” Leave an unmeasured amount blank. Check the step and save it. |
| 75–90 seconds | Open cook mode, read out the cue and show the printable recipe. |

## Questions worth anticipating

**What happens when a gesture is ambiguous?** The system offers a replay point. The cook or family member confirms the visual cue. The app cannot measure volume from arbitrary footage.

**What did the team train?** The original logistic regression model ranks textual descriptions against speech. Its held-out English top-1 result was 83.0% on 414 windows. The small raw Hindi check was 18.5% on 27 windows. Those figures concern ranking only. Show a real clip for the end-to-end behavior.

**Where is the cloud integration?** The optional AWS path sends extracted audio to S3 and Transcribe, then numbered speech and up to 16 sampled JPEGs to a Strands agent on Bedrock. Verify the configuration with a consented clip before presenting it as live.

**What if Wi-Fi fails?** Use the warmed CPU model or enter your own timestamped transcript. The sample recipe is a clearly labeled illustration. The test-pattern clip is a technical smoke test. Neither is an actual recording of the pictured person.
