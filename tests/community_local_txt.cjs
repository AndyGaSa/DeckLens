"use strict";
const assert = require("node:assert/strict");
const { deckText } = require("../static/community-local.js");
assert.equal(deckText([
  {code:"OP05-119", qty:1, kind:"Character"},
  {code:"OP09-119", qty:2, kind:"Character"},
  {code:"OP05-119", qty:3, kind:"Character"},
  {code:"OP09-001", qty:1, kind:"Leader"},
]), "1xOP09-001\n4xOP05-119\n2xOP09-119\n");
console.log("browser TXT formatter: corrected quantities, distinct codes, sum and leader order passed");
