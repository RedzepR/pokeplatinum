"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const core = require("./src/core.js");
const fairy = require("./src/patches/fairy-type.js")(core);

function validate(rom) {
    // Battle logic is compiled from source. Check the resulting overlay for
    // its complete native chart, including Fairy rows and the Foresight tail.
    const overlay = core.getOverlayRange(rom, core.OVERLAY_16);
    const rows = new Uint8Array([
        16,9,0, 9,16,20, 8,9,20, 3,9,20, 1,9,5, 6,9,5,
        17,9,5, 9,1,20, 9,17,20, 9,8,5, 9,10,5, 9,3,5,
        254,254,0, 0,7,0, 1,7,0, 255,255,0,
    ]);
    assert(Buffer.from(rom.slice(overlay.start, overlay.end)).includes(Buffer.from(rows)),
        "Missing compiled Fairy chart");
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
    const rom = new Uint8Array(input);
    fairy.fairyVisualAssets(rom, false, log);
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
    console.log("Verified compiled Fairy chart, all 20 Fairy retypes, and pure Fire Chimchar.");
}

try {
    main();
} catch (error) {
    console.error(`Fairy patch failed: ${error.message}`);
    process.exitCode = 1;
}
