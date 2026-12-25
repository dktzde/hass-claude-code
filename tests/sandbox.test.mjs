// The guard of the other tests: no start script may touch the real system.
import assert from "node:assert/strict";
import { test } from "node:test";
import { relocate } from "./helpers/sandbox.mjs";

test("absolute paths move into the sandbox, other text stays", () => {
  const move = (line) => relocate(line, "/tmp/box");
  assert.equal(move('rm -rf /data/x "/etc/y" > /mnt/z'), 'rm -rf /tmp/box/data/x "/tmp/box/etc/y" > /tmp/box/mnt/z');
  assert.equal(move("curl http://supervisor/info a/b > /dev/null"), "curl http://supervisor/info a/b > /dev/null");
  assert.equal(move("cat << 'EOF' > /etc/x\n/data stays\nEOF\ncat /data"), "cat << 'EOF' > /tmp/box/etc/x\n/data stays\nEOF\ncat /tmp/box/data");
});

test("a path that cannot be moved for sure is refused", () => {
  for (const line of ["rm -rf {/data,/etc}", "cd ${x:-/data}", "PATH=a:/usr/bin"]) {
    assert.throws(() => relocate(line, "/tmp/box"), /real path/, line);
  }
});
