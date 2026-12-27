# Grid data licence

`electricity_maps.json` is not covered by the licence of the code. It is a database
derived from [Electricity Maps](https://www.electricitymaps.com/), republished by the
[Green Web Foundation](https://developers.thegreenwebfoundation.org/co2js/data/electricity-maps/),
and is made available under the
[Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

If you share it, credit Electricity Maps and keep the same licence.
Changes made here: only the carbon intensity per zone is kept.

Update it with `python scripts/update_grid_data.py YEAR`.
