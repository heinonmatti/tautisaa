# Tautisää – design and data contract

A public page that shows the infectious-disease situation in Finland the way a weather page shows weather. The reader is anyone in Finland, on a phone, with no statistics. The page must be understood by scanning icons, with as little text as possible. No forecast: only the level now, its direction and the past weeks.

## What the reader sees

1. **Place picker** – whole country or one of 23 areas (21 wellbeing services counties, Helsinki, Åland). In the opened list an area has its main towns in brackets, for those who do not know which area they live in; the towns are in `site/js/text.js`. The choice is remembered on the device. It also stands in the address, which goes along to the About page and back. On a phone a bar with the place, and nothing else, follows the page.
2. **Big weather icon** for the place with an arrow beside it. The arrow has its word under it, because it is the first one on the page and teaches the others. Under the icon stand the diseases it is about and the level in words.
3. **Four tiles, always:** flu, covid, RSV, colds. Each has an icon, a name, five bars filled up to the level, and the direction. Where the national figure stands in, "koko Suomi" stands under the name. In fog the words "No data" stand in place of the bars and the direction, here and in the rows of the seasonal diseases, so that fog is not read as "none around". One line under the tiles gives the week with its dates and says that each disease is compared with its own earlier weeks. A second line appears when a source has brought nothing new for more than 10 days.
4. **How many are ill** – 20 small human figures showing roughly how many of 20 people have a respiratory infection now, with the range in the heading. The line under them says that any respiratory infection counts and that this is an estimate – one for all of Finland where the area has none of its own. The row stands on a card of its own: under the big icon it was read as people with the disease named there.
5. **The worst disease of each week** – a strip of small icons of the overall level, oldest to newest, with a tick where a month begins. A tap on a week gives its dates, the diseases at that level and the level in words.
6. **Map of Finland** with one icon per area and a chooser: flu, covid, RSV, colds. The heading names the chosen disease. A box under the south coast enlarges Uusimaa: a frame round the same piece of the map and two lines lead to it, and under each icon stand the area and its main town. The key, all five steps in words, stands in the empty corner beside Lapland. A tap on an area selects it and opens a bubble beside its icon: area, level, direction. Where the bubble must lie on the title of the box, the title goes, so that no letters are cut through. An area without a figure of its own is faint and has no icon; its bubble says so and gives the level of the whole country.
7. **Also around now** – rows for norovirus, Lyme disease, tick-borne encephalitis, vole fever and whooping cough, shown only when in season.
8. **Most common in quick tests** – MariPOC's latest week as one bar, split by virus. The small line says that the shares are of the positive tests and not of all. They are rounded so that they add up to 100.
9. **Foot** – the sources, called sources so that THL is not taken for the maker of the page, and one date: that of the last update.

**Two signs are kept apart.** An arrow always means a change. Where nothing has changed, the word "ennallaan" ("steady") stands in its place, because an arrow to the side was taken for "open this". What opens has a small chevron: the tiles in their upper right corner, the seasonal rows at their end.

A tap on a tile opens a sheet. Its head names the disease, the place, the level and what the arrow means, in the past tense, so that it is not read as a forecast. Below stand one line on what the disease is or what is counted, one sentence in plain words, a chart of this season against earlier ones, the number of cases or visits in the latest week, what helps (up to five icons with one to three words each, and no tile behind them, or they look like buttons) and the source. Where the national figure stands in, the head says "koko Suomi", and the sheet begins with the words that the area has no recent measurement of its own. Longer text lives on a separate "About" page. Finnish is the default, with a switch to English.

**The sentence** tells how many weeks of a hundred have been calmer than now. The weeks are its subject, because "more now than in 88 weeks" can be read as "in more than 88 weeks". A share under one week in a hundred is worded as "as little as in the quietest weeks". Where there were no cases in the two weeks, or only a few, the sentence says that instead. In fog it says that the measurements are not enough, and gives no reason: they may be old, too few or left out. It names no place, because it was not clear whose weeks it meant. A small line below it tells what the comparison is and since which year: the weeks of the whole country for an area's own figure, and the country's own past weeks for a national one, also one that stands in for an area. A record has the year in the sentence itself, which would be false without it. Covid always adds that the earlier covid years are not included.

**The chart** shows the five steps as pale bands behind the lines, in the colours of the steps and on the same corrected scale as the icon. Without them the two can seem to disagree: an area may be on a high step although its own earlier winters were higher still. A band that is high enough carries the weather symbol of its step. The lines are two-week means, as the level is, and the title says so: with single weeks the last point stood in another band than the icon on 22 % of the tiles (24 December 2026), with the means on none. Only a guard, which holds the icon down, and the 2-point hold, which keeps it up, can still set the two apart. The one figure under the chart is the number of cases or visits in the latest single week; wastewater and the seasonal diseases have none. The last point is therefore marked with the word "now" and no figure: two figures for the present would look like a mistake. Its value is in the table, in the reading by pointer or arrow keys and in the description for screen readers. With one or two earlier seasons every line has its name; with more, only the highest. The table and the reading match the seasons by the number of the week, because some years have a week 53. The table opens at the present week, which is marked, with the weeks before it above. Each week has the date of its Monday, and the box fades where there is more to scroll to. An area with nothing but single cases gets the national chart, with the national steps and "Koko Suomi" above it, but the figure under it is the area's own.

## Levels

| Level | Icon | In words | Share of reference weeks that were lower | The same for flu |
|---|---|---|---|---|
| 0 | sun | Rauhallista – Calm | under 50 % | under 50 % |
| 1 | sun and cloud | Vähän – Low | 50 – under 75 % | 50 – under 65 % |
| 2 | rain | Kohtalaisesti – Moderate | 75 – under 90 % | 65 – under 80 % |
| 3 | heavy rain | Paljon – High | 90 – under 97 % | 80 – under 97 % |
| 4 | thunderstorm | Harvinaisen paljon – Unusually high | 97 % or more | 97 % or more |
| null | fog | Ei mittaustietoa – Not measured | not measured well enough to say | |

Level 4 is "unusually high" and not "very high": the word is about the disease's own past, and "very high" was read as an amount, as if covid were the most common illness.

**Flu has cut points of its own**, 50 / 65 / 80 / 97. Checked against THL's own weekly flu-activity maps for the wellbeing services counties, the common cut points gave the same step in 66 % of cases and were nearly always too low; these give 75–82 % in three seasons that were not used to choose them. For flu the steps therefore follow THL's levels as closely as one simple rule can.

**A level goes up at its cut point, but down only when the share is at least 2 points under the cut point it falls through**, so that it does not flicker on the edge from week to week. The levels are worked out forward through the whole series, so the strip of past weeks and the present level agree. The guards and the rule for a short reference have the last word. A week in fog starts the level afresh.

**The value** is the mean of the two latest usable weeks (or wastewater samples), called `x`.

**The reference** is the national series of the same two-week means:
- flu, RSV, norovirus, whooping cough: 2018 to now, without weeks 12/2020 – 35/2022 (pandemic measures);
- Lyme, tick-borne encephalitis, vole fever: 2018 to now;
- colds: 2023 to now (earlier years lack many providers);
- covid: wastewater samples from 30 December 2024 (the start of the present laboratory method).

**A short reference** (fewer than three full winters – covid, for now) cannot show what the worst 3 % looks like. There level 4 is given only to a record; otherwise the level is at most 3. A winter is full when every month from October to April has a value.

**An area** is compared after correcting for how much it normally finds: `x × (national total ÷ area total)` over the same window, per head of population for cases. Window: 104 weeks for cases, 52 weeks for colds visits, all shared sample dates for wastewater. This keeps an area that tests a lot from looking stormy for that reason alone.

**Guards.** Fewer than 3 cases in the two weeks: the level is at most 1; fewer than 10: at most 2. An area whose 52-week incidence is under a quarter of the national one: fog. An area whose laboratories have fallen silent (see "Silent weeks"): fog. Colds with under 5 visits a week in either of the two weeks: fog. Covid in an area with no measured treatment plant: the national level, marked as national. The same goes for a plant that has fallen silent: its latest sample is more than 14 days older than the latest national one.

**Colds visits come from public health centres only.** Private chains are left out: their reporting jumps. A provider is also left out, for its area and for the whole country, while its reporting has clearly changed. The measure is its visits in the latest 8 usable weeks against the same weeks a year earlier, as a percentage of the median provider's ratio. Under 60 % or over 167 % is a clear change; from 64 to 156 % there is clearly none. In between, the week before decides, and so on back through 52 usable weeks. So the last clear verdict stands, and a provider near a limit does not move its area in and out of fog from day to day. With no clear verdict in that time the provider counts. The newest week is not settled yet: alone it decides only under 57 % or over 175 %. A week gives no verdict on a provider with under 20 visits a week in both periods. A provider with no visits a year earlier counts as changed; one with no visits in either period does not. So a provider that has closed is left out for about a year and then counts in the past again: by then the one that took over its patients counts too, and without the closed one the past would look calmer than it was. If the providers left out made up over half of the area's visits in the past 52 weeks: fog. The national figure is the sum of the providers kept. The same series feeds the season factor of "ill of 20".

**Holiday weeks.** Health centres close at Christmas, so visits fall while illness does not. Weeks 52, 53 and 1 are not used for visits, neither now nor in the reference; the level of week 51 stands until week 2 is in.

**Too old.** If the latest usable week ended more than 28 days before the build (35 for wastewater samples): fog. For visits the holiday weeks since then are not counted, or week 51 would turn to fog just before week 2 comes in. Seasonal diseases are then not shown. Only the builder turns tiles to fog. If it has stopped, and `generated` is more than 14 days old when the page opens, the page shows the date of the last update and no weather.

**A source that fails** keeps its last good values, with their old date, until they are too old, and the log warns. A valid answer that has lost its latest figures is a failure too. To see that, the newest national figures of the earlier `series.json` are added up over the diseases of the source, and so are the figures of the same weeks in the new answer: the new sum must be at least half of the old one. A figure that is too old by now is not compared, so a lasting change at the source gets through once the old figures have turned to fog. A register that fails before there is any earlier file stops the build.

**Overall level** is the highest of the four tiles, as with weather warnings, now and in the past weeks. A borrowed national value counts in full: it is the best estimate there is for such an area, and an area must not look calmer merely because nobody measures there. It is marked instead: the line under the big icon says "Covid across Finland" and names the diseases measured in the area first, so that the words cannot seem to cover a neighbour. "All" stands there only when all four are the area's own. The arrow is the steepest among the tiles at the overall level (a rise before a fall). The map does not show the overall level: with the national covid figure in most areas it was the same storm everywhere. It opens on the disease measured area by area (flu, RSV or colds) that is highest in the whole country.

**Usable week.** A week counts from three days after it ends (compared with the source's own update date). If the national figure of the newest week is under half of the week before, results are still arriving: step back one week, at most two steps.

**Silent weeks.** THL's tables go on when the reports behind them stop, and fill with zeros. So every week must show a sign of life. For the register it is the national sum of 13 groups of infections that together are found at much the same rate all year, such as chlamydia, salmonella and Lyme disease. For visits it is the national number of colds visits, without the holiday weeks. A week is silent when it holds under a quarter of the usual week, which is the median of the latest 8 weeks that were not silent themselves. Real weeks stay well above that: the lowest are 46 % for the register (since 2018) and 53 % for visits (since 2023). A silent week is missing, not zero: it is taken out of all series of the source, so that the last good week stands until it is too old. The log warns when the newest week that should be in is silent.

An area can fall silent while the rest of the country goes on. That is so when all it reported to the register in the two weeks, every group counted, is under a quarter of two usual weeks. Its usual week is the median of its 13 groups over the 26 weeks before. Areas with a usual week of under 5 reports are not judged, because they vary by chance.

**Direction** compares `x` with the same mean two weeks earlier: ratio 2 or more = `2`, 1,25 or more = `1`, 0,8 or less = `-1`, 0,5 or less = `-2`, otherwise `0`. For counts the change must also exceed 1,64 × √(sum of the two counts).

**Ill of 20** = 20 × (2–4 infections a year × 7–10 days ÷ 365) × season factor. Season factor = `x` of respiratory visits ÷ their mean over the latest 52 weeks, for the area where its visits are usable, otherwise national.

**In season** = the national four-week mean is above 60 % of its reference weeks, or the level is 2 or more. Lyme disease and tick-borne encephalitis are shown only in weeks 17–45, when ticks are active: their laboratory findings trickle in all winter from old infections.

## Sources

- THL, Infectious Diseases Register, weekly cube `ttr/casesweek/fact_ttr_casesweek` (CC BY 4.0).
- THL, Avohilmo quick reports, `avopika/pikarap04/fact_ahil_pikarap04`: visits for acute respiratory infection by provider and week (CC BY 4.0). Colds = ICD-10 J00–J06 and ICPC-2 R74. All respiratory = those plus R80, J10 and J11.
- THL, weekly report on respiratory viruses in wastewater (CC BY 4.0), through the CSV mirror `github.com/turvanen/jatevedet`. **The file has a `Virus` column: SARS-CoV-2, Influenssa A and Influenssa B. Never read it without filtering on that column.**
- ArcDia International, mariCloud: chart of positive MariPOC quick tests in Finland, six weeks, `epi_img_en.png`. It has no numbers on its axis, so only shares and relative heights are read from it.
- Statistics Finland: boundaries, `tilastointialueet:hyvinvointialue4500k_2026` (CC BY 4.0).

THL's fact queries answer 403 to any bare dimension or `filter=`. Pin every dimension to a member, and use a root member to expand one.

## Data files (written by `pipeline/`, read by `site/`)

`site/data/latest.json`

```json
{
  "generated": "2026-12-24T02:40:00+02:00",
  "updated": {"register": "2026-12-23", "visits": "2026-12-23", "wastewater": "2026-12-14", "maripoc": "2026-12-20"},
  "places": [{"id": "fi", "fi": "Koko Suomi", "en": "Finland", "pop": 5652881}],
  "now": {
    "fi": {
      "overall": {"level": 4, "worst": ["covid"], "dir": 2, "weeks": [{"week": "2026-W42", "level": 1}]},
      "ill20": {"low": 0.9, "high": 2.5, "from": "own"},
      "flu": {"level": 3, "pct": 88, "dir": 2, "from": "own", "basis": "lab", "week": "2026-W51",
              "cases": 1411, "per100k": 25.0, "record": false, "edges": [1.64, 5.08, 13.5, 34.7],
              "weeks": [{"week": "2026-W42", "level": 0}]}
    }
  },
  "season": {"show": ["puumala"], "fi": {"puumala": {"level": 2, "pct": 76, "dir": 0, "edges": [0.34, 0.5, 0.63, 0.88]}},
             "kymenlaakso": {}},
  "maripoc": {"weeks": [{"from": "2026-12-14", "to": "2026-12-20", "height": 1.0,
              "share": {"flu_a": 0.65, "flu_b": 0.01, "covid": 0.16, "rsv": 0.04, "other": 0.14}}]}
}
```

- Every place has all four of `flu`, `covid`, `rsv`, `colds`. `from` is `own` or `fi` (the national value stands in). `basis` is `lab`, `visits` or `wastewater`. `level` may be `null` (fog); then `dir` is `null` too.
- `weeks` holds the ten latest usable weeks, oldest first.
- `overall.worst` names the tiles at the overall level.
- `cases` and `per100k` are the latest usable single week; for colds they are visits; for covid they are `null` and `rna` holds the wastewater value. The page shows only `cases`; the rest is in its table, from `series.json`.
- `record` is true when the value is higher than every earlier two-week mean of the country, those of the left-out pandemic weeks included: the page words it as "more than at any time since the start of 2018", and RSV peaked in those weeks. The level keeps its own reference.
- `edges` holds the four values above which levels 1 to 4 begin, for the bands of the chart and in its unit: per 100 000 people a week, or RNA. They follow from the share alone, without the 2-point hold and the guards. For an area the correction is undone (`national value × area total ÷ national total`), so they are on the scale of the area's own figures. With a short reference level 4 begins at the highest reference value. For the country itself its own latest week is left out of the reference here, so that a record stands above the edge of level 4 and not on it. A borrowed tile has the national edges; in fog `edges` is `null`. The entries of `season` have them too.
- `ill20` is `null` when the country has no visits, or only ones that are too old.

`site/data/series.json` – for the charts: `{"flu": {"fi": {"2025": [[27, 0.4], [28, 0.2]]}}}`. The key is the year in which the season starts (week 27), each pair is ISO week and value: per 100 000 for cases and visits, RNA value for covid. Only usable weeks. The chart draws every value as the mean of itself and the one before it. Seasonal diseases too, national and by area where THL publishes them.

`site/data/map.json` – the outlines of the areas and the points of their icons, with those of Uusimaa a second time in the enlarged box. `pipeline/make_map.py` writes it, by hand when the boundaries change; its first lines tell what it holds.

Place ids and names: `pipeline/places.json`.

`site/data/helps.json` – what helps, written by hand: for each disease `what`, one to five `items` (icon, label in Finnish and English) and `sources`, up to three links for each language. `what` is one line of at most 14 words: what the disease is or, for flu, covid and colds, what the figure counts. For colds it follows the names of the visits in THL's cube (J00–J06 and R74 are in, the codes of flu and covid are not). An action is listed when the evidence is strong, or when the evidence points the right way, the action costs little and a linked page advises it. Labels have at most three words. Every label and every other `what` must be found on a linked page: read the page again before changing either (all read on 24 December 2026). Where THL and the evidence differ, the label follows the evidence. Five items stand three and two: first what protects oneself, then what protects others.

**Masks** follow the final report of the research project on the lessons of the covid pandemic (Publications of the Government's analysis, assessment and research activities 2026:2, chapter 3, https://urn.fi/URN:ISBN:978-952-287-974-5), by the owner's decision of 24 December 2026. It says that masks and respirators limit the spread, that a surgical mask protects others best but its wearer too, that a respirator is clearly better at both, and that randomised trials of the pandemic years support masks in the population. So flu and covid have two labels. "FFP2-maski tungoksessa" is for the one who wants to stay well: the Finnish Institute of Occupational Health advises FFP2 or FFP3 "kokoontumisissa ja julkisissa liikennevälineissä", and ECDC recommends a mask, "or preferably an FFP2 respirator", to older people and people with health conditions in confined public spaces. "Maski, jos oireita" is ECDC's "Use a face mask if you have symptoms".
