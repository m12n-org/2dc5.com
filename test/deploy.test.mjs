// The deploy workflow's log is public: check the filter the upload's output goes through, on lines such as Wrangler prints.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { test } from "node:test";

const workflow = readFileSync(new URL("../.github/workflows/deploy.yml", import.meta.url), "utf8");

test("the upload's log names no deployment address, and a failed upload still fails the step", () => {
  const step = workflow.slice(workflow.indexOf("- name: Upload to Cloudflare Pages"), workflow.indexOf("- name: Check the live site answers"));
  assert.match(step, /^\s+shell: bash$/m);
  const filter = /\| sed -E '([^']+)'/.exec(step)[1];
  const printed = "Deployment complete! https://c0ffee12.2dc5-com.pages.dev\nAlias: https://main.2dc5-com.pages.dev\nUploaded 3 files\n";
  assert.equal(execFileSync("sed", ["-E", filter], { input: printed, encoding: "utf8" }), "Deployment complete! (deployment address)\nAlias: (deployment address)\nUploaded 3 files\n");
});
