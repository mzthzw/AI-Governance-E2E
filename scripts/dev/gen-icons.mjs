import fs from 'fs';
const NM = process.env.NM || 'node_modules';
const names = ("house flag scale shield-check boxes globe network grid-3x3 file-search book-open search chevron-right chevron-down chevron-left " +
"arrow-left arrow-right arrow-up-right download printer sun moon check circle-check x circle-alert triangle-alert octagon-x info calendar " +
"user clock file-code file-text link external-link filter message-square git-commit-horizontal layers database wrench bot brain " +
"message-circle server scroll-text workflow settings users building-2 command circle-dashed circle-dot circle-slash list-checks history " +
"map shield-alert gavel landmark folder-open panel-left more-horizontal copy chevrons-up-down zoom-in zoom-out locate-fixed library " +
"square-pen undo-2 circle hard-drive key-round eye lock list " +
"activity sliders-horizontal upload send terminal flask-conical loader-circle refresh-cw plus trash-2 git-branch play ban").split(/\s+/);
const out = {}; const missing = [];
for (const n of names) {
  const f = `${NM}/lucide-static/icons/${n}.svg`;
  if (!fs.existsSync(f)) { missing.push(n); continue; }
  const s = fs.readFileSync(f, 'utf8');
  out[n] = s.replace(/^[\s\S]*?<svg[^>]*>/, '').replace(/<\/svg>\s*$/, '').replace(/\s*\n\s*/g, '').trim();
}
const flags = {};
for (const c of 'eu gb us cn kr jp vn sg in au ca br'.split(' ')) {
  flags[c] = fs.readFileSync(`${NM}/flag-icons/flags/4x3/${c}.svg`, 'utf8').replace(/<\?xml[^>]*>/, '').replace(/\s*\n\s*/g, ' ').trim();
}
fs.writeFileSync(process.argv[2] || 'icons.js', 'window.AIGOV_ICONS=' + JSON.stringify(out) + ';\nwindow.AIGOV_FLAGS=' + JSON.stringify(flags) + ';\n');
console.log('missing', missing, 'size', fs.statSync('icons.js').size);
