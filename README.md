# Gadgets Galore daily Reels

A free GitHub Actions job builds a 12-second 1080x1920 video of each day's Gadgets Galore product
(from `https://gadgets-galore.co.uk/shop/daily-post.json`) and publishes it on GitHub Pages:
`https://gadgetsgalore999.github.io/gadgetsgalore-reels/reels/<date>.mp4` plus `<date>.json`.

- Runs about 02:20 and 09:50 UK time. Builds today and tomorrow.
- Only in-stock products get a video. Guide and repair-guide days are skipped (the picture post is used).
- Words on screen and in the voiceover come only from the product data (name, price) plus the shop's
  name, strapline and web address. No delivery, stock, discount, warranty or "genuine" claims.
- Free voice (Kokoro, bf_emma + af_heart, speed 1.15) and generated music (no copyright).
- The shop only adds the `video` link to its daily post when the `sig` (md5 of `message|photo|gg-reel1`)
  matches that day's post, so Make posts a Reel when there's a matching video, otherwise the picture.

Run it by hand: Actions → Build daily Reels → Run workflow. Tick "Preview only" to get the videos as a
download without publishing them.
