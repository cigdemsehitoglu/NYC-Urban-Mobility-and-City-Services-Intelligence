# Official NYC Taxi Zone geography source

- NYC TLC trip record page: https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
- NYC Open Data Taxi Zones: https://data.cityofnewyork.us/Transportation/NYC-Taxi-Zones/8meu-9t5y
- TLC user's guide historically lists the taxi-zone shapefile at `https://s3.amazonaws.com/nyc-tlc/misc/taxi_zones.zip` and lookup CSV at `https://s3.amazonaws.com/nyc-tlc/misc/taxi+_zone_lookup.csv`.

Join `LocationID` to `pickup_location_id`. NYC Taxi Zones are approximate neighborhood zones, not exact census/community boundaries. The NYC Open Data page reports 263 rows, fields for geometry, zone, location ID and borough, and notes that license is unspecified. Check source terms and attribution before redistribution. This package does not download or redistribute the shapefile.
