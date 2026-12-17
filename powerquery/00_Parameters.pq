// Create these two as Power Query parameters (Home > Manage Parameters > New Parameter),
// or paste each block into a Blank Query and name it as shown.

// ProjectFolder  (type: Text) - folder that contains data\ and output\, no trailing slash
"C:\Users\you\tax-risk-dashboard"

// AsOfDate  (type: Date) - the "today" used for unfiled returns; must match src/config.py
#date(2026, 11, 25)
