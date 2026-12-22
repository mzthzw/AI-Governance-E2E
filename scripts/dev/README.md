# Front-end asset generators (maintainers only)

The app in `app/` ships with pre-generated assets, so users never need Node. To regenerate them:

```bash
mkdir /tmp/aigov-assets && cd /tmp/aigov-assets && npm init -y
npm i lucide-static flag-icons @fontsource-variable/inter
NM=$PWD/node_modules node /path/to/AI-Gov/scripts/dev/gen-icons.mjs /path/to/AI-Gov/app/assets/icons.js
cp node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2 /path/to/AI-Gov/app/assets/inter-var.woff2
```

Add an icon by appending its Lucide name to the list in `gen-icons.mjs`.
