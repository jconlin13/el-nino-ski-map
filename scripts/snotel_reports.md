# SNOTEL pulls (NRCS Report Generator)

All values are snow water equivalent as a percentage of the 1991–2020 median, start-of-day values.

**This season so far (Dec. 16, 2026)**, one request per state (CA, CO, NM, NV, UT), saved as `data/raw/snotel_now_<ST>.csv`
(columns: station id, latitude, longitude, elevation ft, % of median):

```
https://wcc.sc.egov.usda.gov/reportGenerator/view_csv/customMultipleStationReport/daily/start_of_period/network=%22SNTL%22%20AND%20state=%22CO%22%20AND%20outServiceDate=%222100-01-01%22%7Cname/0,0/stationId,latitude,longitude,elevation,WTEQ::pctOfMedian_1991
```

**Past super El Niños**, for the 66 stations within reach of a Western resort, on Feb. 1 and Apr. 1 of 1983, 1998 and 2016,
saved as `data/raw/hist_<YYYY>-<MM>.txt` (station id, % of median). Station list is `<id>:<ST>:SNTL` joined with `|`:

```
https://wcc.sc.egov.usda.gov/reportGenerator/view_csv/customMultipleStationReport/daily/start_of_period/<STATIONS>%7Cid=%22%22%7Cname/2016-02-01,2016-02-01/stationId,WTEQ::pctOfMedian_1991
```

Readings of zero are treated as missing in the averages. Spot check: Wolf Creek Summit (874) on 2016-02-01 start of day
reads 22.9 in against a 19.2 in median = 119%, matching the file.
