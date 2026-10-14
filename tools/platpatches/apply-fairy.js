"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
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
    // Verify source-driven data so intentional balance retypes remain valid.
    const root = path.resolve(__dirname, "../..");
    function enumValues(filename) {
        const values = {};
        let next = 0;
        for (const raw of fs.readFileSync(path.join(root, filename), "utf8").trim().split(/\r?\n/)) {
            const [name, alias] = raw.split("=").map(value => value.trim());
            const value = alias ? values[alias] : next;
            assert(Number.isInteger(value), `Unknown enum alias: ${raw}`);
            values[name] = value;
            next = value + 1;
        }
        return values;
    }
    const typeIds = enumValues("generated/pokemon_types.txt");
    const abilityIds = enumValues("generated/abilities.txt");
    const species = fs.readFileSync(path.join(root, "generated/species.txt"), "utf8").trim().split(/\r?\n/);
    const entries = [];
    for (let id = 1; id <= 493; id++) {
        entries.push([id, species[id].replace(/^SPECIES_/, "").toLowerCase() + "/data.json"]);
    }
    const alternateForms = [
        [496, "deoxys/attack"], [497, "deoxys/defense"], [498, "deoxys/speed"],
        [499, "wormadam/sandy"], [500, "wormadam/trash"], [501, "giratina/origin"],
        [502, "shaymin/sky"], [503, "rotom/heat"], [504, "rotom/wash"],
        [505, "rotom/frost"], [506, "rotom/fan"], [507, "rotom/mow"],
    ];
    for (const [id, directory] of alternateForms) {
        const [name, form] = directory.split("/");
        entries.push([id, `${name}/forms/${form}/data.json`]);
    }
    for (const [id, filename] of entries) {
        const data = JSON.parse(fs.readFileSync(path.join(root, "res/pokemon", filename), "utf8"));
        const member = core.narcMemberBytes(narc, id);
        const stats = data.base_stats;
        assert.deepEqual(Array.from(member.slice(0, 6)),
            [stats.hp, stats.attack, stats.defense, stats.speed, stats.special_attack, stats.special_defense],
            `Incorrect personal-data stats: ${filename}`);
        assert.deepEqual(Array.from(member.slice(6, 8)), data.types.map(type => typeIds[type]),
            `Incorrect personal-data types: ${filename}`);
        assert.deepEqual(Array.from(member.slice(22, 24)), data.abilities.map(ability => abilityIds[ability]),
            `Incorrect personal-data abilities: ${filename}`);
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
    console.log("Verified compiled Fairy chart and source stats, types and abilities for all 505 ordinary species/form entries.");
}

try {
    main();
} catch (error) {
    console.error(`Fairy patch failed: ${error.message}`);
    process.exitCode = 1;
}
