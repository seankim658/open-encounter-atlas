# Map label fonts

MapLibre draws the basemap's place names from these glyph files, which hold Noto Sans in the ranges of characters MapLibre asks for by name. The site serves them itself, so the map loads no fonts from other hosts.

They are copied unchanged from the `fonts/` folder of [protomaps/basemaps-assets](https://github.com/protomaps/basemaps-assets) at commit `028c18f713baecad011301ff7a69acc39bcc2ae7` (2025-10-31). Their folder names are the font names the Protomaps basemap style asks for, so keep them as they are. To update them, copy that folder again from a newer commit and change the commit named here.

Noto Sans is licensed under the SIL Open Font License 1.1, in `OFL.txt`, which must stay beside the files.
