import { execFileSync } from 'node:child_process'
import { copyFileSync, mkdirSync, readFileSync } from 'node:fs'
import { join, resolve } from 'node:path'

const here = import.meta.dirname
const cydoc = resolve(process.env.CYDOC_DIR || join(here, '../../CyDoc'))
const pkg = JSON.parse(readFileSync(join(cydoc, 'package.json'), 'utf8'))
if (pkg.name !== 'cydoc' || pkg.version !== '0.2.0') {
  throw new Error('Set CYDOC_DIR to a built CyDoc 0.2.0 checkout.')
}

mkdirSync(join(here, 'assets'), { recursive: true })
for (const command of ['build', 'check']) {
  execFileSync(process.execPath, [join(cydoc, 'tools/cli.mjs'), command, 'cydoc.config.json'],
    { cwd: here, stdio: 'inherit' })
}
copyFileSync(join(cydoc, 'LICENSE'), join(here, '../Documentation/DocData/CyDoc.LICENSE.txt'))
