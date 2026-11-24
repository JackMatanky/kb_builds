'use strict'
// Load an Ergogen PCB template the way Ergogen does and run one function.
//
// usage: node template_harness.js <ergogen_dir> <stock|template.js> <mode> <json>
//   mode body:    json is the params object for body(). nets, footprints and
//                 outlines hold plain strings. Prints {ok, text}.
//   mode outline: json is {layer}. Converts a fixed model. Prints {ok, text}.
// Errors print {ok: false, error}.
const fs = require('fs')
const path = require('path')

const [, , ergogen_dir, source, mode, payload] = process.argv
const makerjs = require(path.join(ergogen_dir, 'node_modules/makerjs'))
const package_json = require(path.join(ergogen_dir, 'package.json'))

// Same rules as fake_require in ergogen src/io.js for bundled templates.
const fake_require = name => {
    if (name.endsWith('package.json')) return package_json
    if (name === 'makerjs') return makerjs
    throw new Error(`Unknown dependency "${name}"`)
}

const load = () => {
    if (source === 'stock') {
        return require(path.join(ergogen_dir, 'src/templates/kicad8.js'))
    }
    const text = fs.readFileSync(source, 'utf8')
    const prefix = 'const module = {};\n\n'
    const suffix = '\n\nreturn module.exports;'
    return new Function('require', prefix + text + suffix)(fake_require)
}

const model = () => {
    const rounded = makerjs.model.outline(new makerjs.models.Rectangle(20, 12), 2, 0)
    return {
        models: {rounded},
        paths: {hole: new makerjs.paths.Circle([30, 0], 4)},
    }
}

try {
    const template = load()
    const args = JSON.parse(payload)
    const before = JSON.stringify(args)
    const text = mode === 'body'
        ? template.body(args)
        : template.convert_outline(model(), args.layer)
    const unchanged = JSON.stringify(args) === before
    process.stdout.write(JSON.stringify({ok: true, text, unchanged}))
} catch (err) {
    process.stdout.write(JSON.stringify({ok: false, error: String(err.message)}))
}
