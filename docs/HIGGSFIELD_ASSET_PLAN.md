# Higgsfield Asset Plan (Stage 1: plan and cost, no generation yet)

The app already runs without any generated media (it uses built-in artwork). These assets make it
look photographic. Nothing below has been generated: the Higgsfield workspace had **0 credits** when
this plan was written, and generation only starts after you approve the cost.

## Model and estimated cost
Model: **GPT Image 2.6** (Higgsfield's recommended default for photos and product shots), 2k, high quality.
Prices were read from Higgsfield's own cost preflight (nothing was charged).

| Asset | Count | Credits each | Subtotal |
|---|---|---|---|
| Dish photos (4:3) | 5 | 2 | 10 |
| Hero still (16:9) | 1 | 2 | 2 |
| **Required total** | | | **12** |
| Hero loop video, 5 s, 16:9 (optional, Seedance 2.5) | 1 | 35 | 35 |
| **Total with video** | | | **47** |

## Shared style line (append to every prompt, keeps the set consistent)
> Professional food photography, dark slate backdrop, warm golden-hour rim light from the upper right,
> shallow depth of field, gentle steam, rich saffron and ember tones, ultra-detailed, no text, no logos, no people.

## Prompts
| File | Prompt (then add the shared style line) |
|---|---|
| `static/dishes/M101.jpg` | A paneer tikka wrap cut in half on a dark slate board, charred paneer cubes, mint chutney, sliced onions, 4:3 |
| `static/dishes/M102.jpg` | A veggie supreme burger with a crisp veg patty, melted cheese, fresh lettuce in a toasted bun, 4:3 |
| `static/dishes/M103.jpg` | A paper cone of golden masala fries dusted with red spice mix, 4:3 |
| `static/dishes/M104.jpg` | A tall glass of creamy cold coffee with condensation and ice, coffee beans scattered around, 4:3 |
| `static/dishes/M105.jpg` | A grilled cheese sandwich pulled apart showing molten cheese, 4:3 |
| `static/hero.jpg` | Wide cinematic overhead shot of a glowing professional kitchen pass at golden hour, fire, steam and sparks rising, copper pans, empty space on the left for headline text, 16:9 |
| `static/hero.mp4` (optional) | Image-to-video from `hero.jpg`: slow push-in, drifting steam and rising embers, seamless gentle motion, no cuts, no text, 5 seconds, 16:9 |

## Dropping the files in
Put the files at the paths above (JPG, PNG or WebP; the hero video can be MP4 or WebM).
The customer menu, dish spotlight and hero pick them up automatically on the next refresh.
Dish photos can also be uploaded from **Manager > Menu & Recipes > Dish photo**.
