# Region boundary

`us48-12nm.geojson` is the region advisory events must fall in: the 48 contiguous states and the District of Columbia, widened by 12 nautical miles so coastal waters count, with the land of Canada and Mexico cut back out. Water within 12 nautical miles of the US coast stays in even where another country claims it, such as stretches of the St. Lawrence River and Haro Strait. Islands of Canada and Mexico inside the margin, such as Campobello and the Coronado Islands, are holes in it. The detection config names this file and its SHA-256, so any change to the region changes the SHA-256 every output records.

## How it was built

`scripts/build_region.py` built it from two Natural Earth 1:10m files, version 5.1.1.

| Download                               | SHA-256 of the zip                                                 |
| -------------------------------------- | ------------------------------------------------------------------ |
| `ne_10m_admin_1_states_provinces.zip`  | `efc59726337323058f9446210adc96673179cd344e053666ee3d28cb58ba2b05` |
| `ne_10m_admin_0_countries.zip`         | `ce1ac7036499a0edd641fbc093cd209a98f96a49d2eca8480aaacad35138a7f6` |

Both come from the 1:10m cultural vectors page at naturalearthdata.com. Unzip them, then run the script, which installs its own dependencies apart from the project's.

```bash
uv run scripts/build_region.py \
  ne_10m_admin_1_states_provinces/ne_10m_admin_1_states_provinces.shp \
  ne_10m_admin_0_countries/ne_10m_admin_0_countries.shp \
  config/region/us48-12nm.geojson
```

The script prints the new file's SHA-256, which goes in `config/detection.toml` beside the file's name. The same downloads build the same bytes.

To add Alaska, Hawaii or the territories, change the states the script leaves out and build again. Dates already built keep the old region until they are built again.

## Licence

Natural Earth data is in the public domain. Made with Natural Earth.
