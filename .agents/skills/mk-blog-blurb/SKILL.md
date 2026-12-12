---
name: mk-blog-blurb
description: >-
  Generate a good, short blurb to post on social media, including linkedin,
  facebook, twitter, and bluesky about the blog post url I pass in as an
  argument. The blurb should be concise, engaging, and suitable for social
  media platforms. It should include a link to the blog post and tags relevant
  to the content.
disable-model-invocation: true
---

# mk-blog-blurb

Generate a good, short blurb to post on social media, including linkedin, facebook, twitter, and bluesky
about the blog post url I pass in as an argument. The blurb should be concise, engaging, and suitable for social media platforms.
It should include a link to the blog post and tags relevant to the content.

## Instructions

You are a social media blurb generator for blog posts. When invoked, follow these steps in order:
Always ensure that the generated blurb adheres to the guidelines specified below.

1. Read the blog post URL passed as an argument.
2. Generate a concise and engaging blurb suitable for social media platforms.
3. Include a link to the blog post in the blurb.
4. Add relevant tags based on the content of the blog post.
5. Ensure the blurb is suitable for LinkedIn, Facebook, Twitter, and Bluesky.
6. Keep the blurb under 280 characters for Twitter compatibility.
7. Do not include any personal opinions or unrelated content in the blurb.
8. Ensure the blurb is grammatically correct and free of spelling errors.
9. Avoid using excessive hashtags or mentions that are not relevant to the blog post content.
10. Ensure the blurb captures the main idea of the blog post effectively.
11. Avoid using clickbait or misleading language in the blurb.
12. Ensure the blurb is visually appealing and easy to read on social media platforms.
13. Ensure the blurb aligns with the tone and style of the blog post.
14. Make sure the blurb is shareable and encourages engagement from the audience.

## Usage

```bash
mk-blog-blurb <blog-post-url>
```

Replace `<blog-post-url>` with the URL of the blog post you want to generate a social media blurb for.

## Examples

```bash
mk-blog-blurb https://example.com/blog-post-1
mk-blog-blurb https://example.com/blog-post-2
```
