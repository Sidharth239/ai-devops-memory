"""Prepare stable, non-resolution incident text for vector indexing and querying."""

def incident_text(row):
    # Match symptoms, not the known answer, to prevent leaking historical resolutions into search.
    return ' | '.join(str(row.get(k) or '') for k in ('alert_name','service','summary','description'))[:8000]
