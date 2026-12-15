const fs = require("fs");
function el() {
  return { style:{}, dataset:{}, classList:{add(){},remove(){},toggle(){},contains(){return false}},
    addEventListener(){}, querySelector(){return el()}, querySelectorAll(){return []},
    appendChild(){}, closest(){return el()}, setAttribute(){}, removeAttribute(){},
    textContent:"", innerHTML:"", src:"", href:"" };
}
const posts = fs.readFileSync("/tmp/posts.json","utf8");
global.document = {
  getElementById(id){ const e = el(); if(id==="posts-data") e.textContent = posts; return e; },
  querySelectorAll(){ return []; },
  createElement(){ return el(); },
  addEventListener(){}, body: el(),
};
global.localStorage = { getItem(){return null}, setItem(){} };
try {
  eval(fs.readFileSync("/tmp/page.js","utf8"));
  console.log("SCRIPT RAN OK");
} catch(e) {
  console.log("SCRIPT ERROR:", e.message);
}
