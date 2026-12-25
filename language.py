"""A single language is selected before starting a session."""
chinese = False


def tr(english, simplified):
    return simplified if chinese else english
