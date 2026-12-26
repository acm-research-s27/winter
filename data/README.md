# The 40 pilot items

`pilot_40.csv` is a copy of the "Pilot 40" tab in our labelling spreadsheet: 10 stop, 10 start, 10 hold and 10 new dose, from 40 different reports.

If `pilot_40.csv` isn't here, you have a shared copy of this folder. We leave the file out of those until we've confirmed that the passages can be shared. The full copy is in the private repo.

The reports come from MTSamples, a set of sample medical transcriptions. We took them from https://github.com/salgadev/medical-nlp (`data/mtsamples.csv`). Only 15 of the 40 are discharge reports and the rest are other clinical notes, so call these "clinical notes", not "discharge instructions".

Sithranjan did the labels, and a clinician hasn't checked them yet. `python pilot.py check` lists anything still open.

**License:** the person who uploaded the data to Kaggle tagged it CC0 (free to use). We haven't confirmed that with mtsamples.com. The MIT license in this repo covers our code, not this data.

Don't edit the CSV by hand. Change the spreadsheet, then run `python pilot.py export <spreadsheet>`.
