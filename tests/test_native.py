"""Trusted CI fixtures only. No model output or local run directories."""
import json
import os
import subprocess
import unittest

from scripts import grade_v020 as g
from scripts.native_grade import PROBES

SWIFT = {
    "TokenBook.swift": """
struct TokenBook {
    private var versions: [String:Int] = [:]
    mutating func advance(_ key: String) -> Int {
        versions[key, default: 0] += 1
        return current(key)
    }
    func current(_ key: String) -> Int { versions[key] ?? 0 }
}
""",
    "SearchCache.swift": """
actor SearchCache {
    private var book = TokenBook()
    private var rows: [String:String] = [:]
    func value(_ key: String) -> String? { rows[key] }
    func invalidate(_ key: String) {
        _ = book.advance(key)
        rows[key] = nil
    }
    func refresh(_ key: String, fetch: @Sendable () async throws -> String) async throws -> String {
        let n = book.advance(key)
        let s = try await fetch()
        if book.current(key) == n { rows[key] = s }
        return s
    }
}
""",
}
TS = {
    "model.ts": """
export type Change = { user:string; id:string; rev:number; source:string; value:string|null };
export function winner(a:Change,b:Change):Change {
  if (a.rev !== b.rev) return a.rev > b.rev ? a : b;
  if ((a.value === null) !== (b.value === null)) return a.value === null ? a : b;
  if (a.source !== b.source) return a.source > b.source ? a : b;
  return (a.value ?? "") > (b.value ?? "") ? a : b;
}
""",
    "sync.ts": """
import { Change, winner } from "./model";
export function merge(base:readonly Change[], incoming:readonly Change[]):Change[] {
  const rows = new Map<string,Change>();
  for (const c of [...base,...incoming]) {
    const key = JSON.stringify([c.user,c.id]);
    const old = rows.get(key);
    rows.set(key, old ? winner(old,c) : c);
  }
  const cmp = (a:string,b:string) => a===b ? 0 : a<b ? -1 : 1;
  return [...rows.values()].map(c=>({...c})).sort((a,b)=>cmp(a.user,b.user)||cmp(a.id,b.id));
}
""",
}


class NativeTests(unittest.TestCase):
    def test_manifest(self):
        for k, spec in PROBES.items():
            self.assertEqual(g.CASES[k]["files"], spec[1])
            self.assertFalse(g.grade(k, '{"../filename":""}')["format_ok"])

    @unittest.skipUnless(os.getenv("NATIVE_TEST") == "1", "requires Docker toolchain")
    def test_build_and_regression(self):
        case = os.environ["NATIVE_CASE"]
        image = subprocess.check_output(
            ["docker","image","inspect","--format","{{.Id}}",g.IMAGES[case]],text=True).strip()
        files = SWIFT if case == "swift-03" else TS
        good = g.grade(case, json.dumps(files), image)
        self.assertEqual(good["score"], 7, good)
        if case == "swift-03":
            mutant = dict(files)
            mutant["SearchCache.swift"] = files["SearchCache.swift"].replace("book.current(key) == n", "true")
        else:
            mutant = dict(files)
            mutant["sync.ts"] = files["sync.ts"].replace("JSON.stringify([c.user,c.id])",'c.user+":"+c.id')
        bad = g.grade(case, json.dumps(mutant), image)
        self.assertTrue(bad["compiled"],bad)
        self.assertLess(bad["score"], 7, bad)
        broken = dict(files)
        broken[next(iter(files))] = "let x: Int = false" if case == "swift-03" else "const x:number = false;"
        self.assertFalse(g.grade(case,json.dumps(broken),image)["compiled"])
