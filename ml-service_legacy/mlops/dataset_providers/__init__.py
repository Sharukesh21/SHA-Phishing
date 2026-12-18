from .phishtank import PhishTankProvider
from .openphish import OpenPhishProvider
from .benign import BenignProvider

def get_all_providers():
    return [
        PhishTankProvider(),
        OpenPhishProvider(),
        BenignProvider()
    ]
