# Building the CyNAM manual

Edit `manual/en/` first and update `manual/fr/` with the same page IDs and explicit anchors.
Increment the English `revision` and set `sourceRevision` in the matching translation once it is current.

Use Node.js 22 or later with a built [CyDoc 0.2.0](https://github.com/MrMybal/CyDoc) checkout
(`npm ci` and `npm run build` in that checkout). Place it next to CyNAM or point `CYDOC_DIR`
at its root. From the CyNAM root run

```sh
node .CyDocBuild/build.mjs
```

Both CyDoc commands, `build` and `check`, write the export. The script also includes the reader license.
Open `Documentation/Documentation.html` directly, switch languages and check links and search.
Distribute the whole `Documentation/` folder. The reader needs neither Node.js nor a server.
