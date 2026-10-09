"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const core = require("./src/core.js");
const infrastructure = require("./src/patches/infrastructure.js")(core);
const fairy = require("./src/patches/fairy-type.js")(core);

function validate(rom) {
    const synthetic = core.readSyntheticOverlayMember(rom).member;
    const marker = Buffer.from(synthetic).lastIndexOf("FAIRYTBLV2");
    assert(marker >= 0, "Missing Fairy chart");
    assert.equal(core.readU16(synthetic, marker + 10), 2);
    assert.equal(core.readU16(synthetic, marker + 12), 124);
    assert.equal(core.readU16(synthetic, marker + 14), 16);
    const table = marker + 16;
    const rows = Array.from({ length: 124 }, (_, i) =>
        Array.from(synthetic.slice(table + i * 3, table + i * 3 + 3)));
    for (const expected of [
        [16, 9, 0], [9, 16, 20], [8, 9, 20], [3, 9, 20],
        [1, 9, 5], [6, 9, 5], [17, 9, 5],
        [9, 1, 20], [9, 17, 20], [9, 8, 5], [9, 10, 5], [9, 3, 5],
    ]) {
        assert(rows.some(row => row.every((value, i) => value === expected[i])),
            `Missing Fairy matchup ${expected}`);
    }
    assert.deepEqual(rows[123], [255, 255, 0]);
    const overlay = core.getOverlayRange(rom, core.OVERLAY_16);
    const tableAddress = core.SYNTH_OVERLAY_RAM_BASE + table;
    for (const [offset, delta] of [
        [0x19e60, 1], [0x19e64, 2], [0x1a18c, 0], [0x1a2b4, 0],
        [0x1a300, 1], [0x1a304, 2], [0x1a780, 0], [0x1a784, 1],
        [0x1a788, 2], [0x1a7d4, 0],
    ]) {
        assert.equal(core.readU32(rom, overlay.start + offset), tableAddress + delta,
            `Incorrect type chart pointer at ${offset.toString(16)}`);
    }
    const personal = core.findFileByPath(rom, "poketool/personal/pl_personal.narc");
    const narc = rom.slice(personal.start, personal.end);
    // Gen VI retypes available in Platinum, plus the restored test species.
    // https://bulbapedia.bulbagarden.net/wiki/Fairy_(type)#Changed_types
    for (const [species, type1, type2] of [
        [35, 9, 9], [36, 9, 9], [39, 0, 9], [40, 0, 9],
        [122, 14, 9], [173, 9, 9], [174, 0, 9], [175, 9, 9],
        [176, 9, 2], [183, 11, 9], [184, 11, 9], [209, 9, 9],
        [210, 9, 9], [280, 14, 9], [281, 14, 9], [282, 14, 9],
        [298, 0, 9], [303, 8, 9], [439, 14, 9], [468, 9, 2],
        [390, 10, 10],
    ]) {
        const member = core.narcMemberBytes(narc, species);
        assert.deepEqual(Array.from(member.slice(6, 8)), [type1, type2],
            `Incorrect personal-data types for species ${species}`);
    }
}

function main() {
    const filename = process.argv[2];
    if (!filename) throw new Error("Usage: node apply-fairy.js ROM.nds");
    const input = fs.readFileSync(filename);
    const log = [];
    const rom = infrastructure.arm9Expansion(new Uint8Array(input), false, log);
    fairy.fairyType(rom, false, log);
    validate(rom);
    if (!Buffer.from(rom).equals(input)) {
        const temporary = `${filename}.fairy.tmp`;
        try {
            fs.writeFileSync(temporary, rom);
            fs.renameSync(temporary, filename);
        } finally {
            if (fs.existsSync(temporary)) fs.unlinkSync(temporary);
        }
    }
    for (const line of log) console.log(line);
    console.log("Verified Fairy chart, battle readers, all 20 Fairy retypes, and pure Fire Chimchar.");
}

try {
    main();
} catch (error) {
    console.error(`Fairy patch failed: ${error.message}`);
    process.exitCode = 1;
}
