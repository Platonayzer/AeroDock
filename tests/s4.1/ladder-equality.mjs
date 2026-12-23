/*
    SPDX-FileCopyrightText: 2026 AeroDock contributors
    SPDX-License-Identifier: GPL-3.0-or-later
*/

// AeroDock S4.1 — the QML↔oracle ladder equality test.
//
// WHAT IT PROVES: the responsive-geometry ladder that ships in
// panel/org.aerodock.panel/contents/ui/main.qml (the pure function
// `ladderFit(n, budget, tilePref, margin, spacing)`) computes, for
// every case of a large generated grid, EXACTLY the values the
// machine-verified reference oracle (tests/s4.1/oracle_geometry.py,
// 1,075,251 property checks green) computes — the two implementations
// are one algorithm, not two similar ones.
//
// HOW: the exact function TEXT is extracted from main.qml (the
// tasktools-tests.mjs precedent: test the real source, never a
// copy), re-hosted in a scope that supplies the root constants
// (absMinTile, spacingFloor — read from main.qml itself, so a wrong
// constant cannot pass), and run against a case set emitted by the
// Python oracle.
//
// GATE: the S4.1 product change is NOT implemented yet (the stage is
// gated at the S3 entry control — see tests/s4.1/README.md § 0). This
// test detects that state, reports it as an EXPLAINED SKIP (never as a
// red failure — nothing is broken), and additionally asserts that the
// tree is exactly in the S3 baseline state it claims to be. After the
// implementation lands the skip disappears and every case is a hard
// assertion.
//
// Usage (from the repository root):
//   node --test tests/s4.1/ladder-equality.mjs
// (python3 must be on PATH — the same interpreter validate.py uses.)

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
const repoRoot = join(here, '..', '..');
const mainQmlPath = join(repoRoot, 'panel', 'org.aerodock.panel',
                         'contents', 'ui', 'main.qml');
const oraclePath = join(here, 'oracle_geometry.py');

const GATED_MESSAGE =
    'S4.1 GATE: main.qml contains no ladderFit() function — the ' +
    'responsive-geometry product change is gated at the S3 entry ' +
    'control (S3.6 § G.5 re-verification unconfirmed). This test ' +
    'becomes meaningful only after the S4.1 implementation lands.';

function extractFunction(src) {
    const marker = 'function ladderFit(';
    const start = src.indexOf(marker);
    if (start === -1) {
        return null;
    }
    const open = src.indexOf('{', start);
    // brace counting over line-comment-stripped text (the shipped
    // function keeps '{'/'}' out of its comments — a review rule)
    let depth = 0;
    let i = open;
    while (i < src.length) {
        const lineStart = src.lastIndexOf('\n', i);
        const lineEnd = src.indexOf('\n', i);
        const line = src.slice(lineStart + 1, lineEnd === -1 ? undefined : lineEnd);
        if (line.trim().startsWith('//')) {
            i = lineEnd === -1 ? src.length : lineEnd + 1;
            continue;
        }
        if (src[i] === '{') {
            depth += 1;
        } else if (src[i] === '}') {
            depth -= 1;
            if (depth === 0) {
                return src.slice(start, i + 1);
            }
        }
        i += 1;
    }
    return null;
}

function readRootInt(src, name) {
    const m = src.match(new RegExp('readonly property int ' + name + ':\\s*(\\d+)'));
    if (!m) {
        return null;
    }
    return Number(m[1]);
}

function loadLadder() {
    const src = readFileSync(mainQmlPath, 'utf8');
    const fnText = extractFunction(src);
    if (fnText === null) {
        return null;
    }
    const absMin = readRootInt(src, 'absMinTile');
    const spacingFloor = readRootInt(src, 'spacingFloor');
    if (absMin === null || spacingFloor === null) {
        throw new Error('ladderFit found but the absMinTile/spacingFloor ' +
                        'constants are missing or non-integer in main.qml');
    }
    // Re-host the EXACT shipped text in a scope that supplies the two
    // root constants the QML scope would provide.
    const factory = new Function('absMinTile', 'spacingFloor',
        fnText + '\nreturn ladderFit;');
    return { fn: factory(absMin, spacingFloor), absMin, spacingFloor };
}

const ladder = loadLadder();

test('the S4.1 ladder is present and equals the oracle', (t) => {
    if (ladder === null) {
        t.skip(GATED_MESSAGE);
        return;
    }
    // The case set comes from the Python oracle itself — same tool the
    // static suite runs on.
    const raw = execFileSync('python3',
        [oraclePath, '--emit-cases', '500'], { encoding: 'utf8' });
    const payload = JSON.parse(raw);
    assert.equal(payload.ABS_MIN, ladder.absMin,
        'main.qml absMinTile disagrees with the oracle ABS_MIN');
    assert.equal(payload.SPACING_FLOOR, ladder.spacingFloor,
        'main.qml spacingFloor disagrees with the oracle SPACING_FLOOR');

    let guardCases = 0;
    let valueCases = 0;
    for (const c of payload.cases) {
        const got = ladder.fn(c.n, c.budget, c.tilePref, c.margin, c.spacing);
        if (c.tile === null) {
            guardCases += 1;
            assert.equal(got, null,
                `guard case mismatch: n=${c.n} budget=${c.budget} ` +
                `tilePref=${c.tilePref} M=${c.margin} S=${c.spacing} ` +
                `expected null, got ${JSON.stringify(got)}`);
        } else {
            valueCases += 1;
            assert.ok(got !== null && typeof got.tile === 'number' &&
                      typeof got.spacing === 'number',
                `value case returned null: n=${c.n} budget=${c.budget}`);
            assert.deepEqual([got.tile, got.spacing], [c.tile, c.spacingOut],
                `n=${c.n} budget=${c.budget} tilePref=${c.tilePref} ` +
                `M=${c.margin} S=${c.spacing}: ` +
                `got (${got.tile},${got.spacing}), ` +
                `expected (${c.tile},${c.spacingOut})`);
        }
    }
    assert.ok(guardCases > 0 && valueCases > 0,
        'the emitted case set must cover both guard and value regimes');
    console.log(`[AERODOCK-S4.1] ladder equality: ${valueCases} value ` +
                `cases + ${guardCases} guard cases, all equal to the oracle`);
});

test('gate status is reported honestly when the ladder is absent', { skip: ladder !== null }, () => {
    // Reached only in the gated state: assert the gate itself is the
    // reason (main.qml still carries the S3 baseline).
    const src = readFileSync(mainQmlPath, 'utf8');
    assert.ok(!src.includes('ladderFit'), GATED_MESSAGE);
    assert.ok(src.includes('dockRow.implicitWidth + 2 * internalMargin'),
        'unexpected state: the S2 chain literal is gone but no ladder ' +
        'is present — investigate before running anything else');
    console.log('[AERODOCK-S4.1] GATED: ' + GATED_MESSAGE);
});
