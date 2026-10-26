"""The first monastery groups on SanghaCircle: Thai temples and Thai Forest
monasteries in the UK, checked against public sources in October 2026.

add_starter_monasteries() runs when the app starts, but only on a site that has
no monastery groups yet. So it fills an empty site once, and never brings back a
monastery an admin has deliberately removed.
"""
from models import Group, db

# (name, slug, description)
STARTER_MONASTERIES = [
    # Thai Forest Tradition, lineage of Ajahn Chah
    ("Amaravati Buddhist Monastery", "amaravati",
     "Thai Forest Tradition monastery in the lineage of Ajahn Chah. Great Gaddesden, Hemel Hempstead, Hertfordshire."),
    ("Cittaviveka (Chithurst Buddhist Monastery)", "cittaviveka",
     "Thai Forest Tradition monastery in the lineage of Ajahn Chah, founded 1979. Chithurst, West Sussex."),
    ("Aruna Ratanagiri (Harnham Buddhist Monastery)", "aruna-ratanagiri",
     "Thai Forest Tradition monastery in the lineage of Ajahn Chah. Harnham, Northumberland."),
    ("Hartridge Buddhist Monastery", "hartridge",
     "Thai Forest Tradition monastery in the lineage of Ajahn Chah. Blackdown Hills, East Devon."),
    ("The Forest Hermitage (Wat Pah Santidhamma)", "forest-hermitage",
     "Thai Forest Tradition monastery founded in 1985 by Luang Por Khemadhammo; a branch of "
     "Wat Nong Pah Pong. Lower Fulbrook, Warwick."),
    # Thai temples
    ("Wat Buddhapadipa", "wat-buddhapadipa",
     "Thai Theravada temple under Thai royal patronage, the first Thai temple in the UK. Wimbledon, London."),
    ("Wat Mahathat UK", "wat-mahathat-uk",
     "Thai Theravada temple and meditation centre (formerly Buddhavihara Temple). Kings Bromley, Staffordshire."),
    ("Wat Phra Dhammakaya Manchester (Wat Charoenbhavana)", "wat-phra-dhammakaya-manchester",
     "Thai Theravada temple of the Dhammakaya tradition, opened 2004. Salford, Greater Manchester."),
    ("Wat Phra Dhammakaya London", "wat-phra-dhammakaya-london",
     "Thai Theravada temple of the Dhammakaya tradition. Knaphill, Woking, Surrey."),
    ("Wat Buddharam Leeds", "wat-buddharam-leeds",
     "Thai Theravada temple in a former Victorian hotel. Cliff Road, Leeds."),
    ("Wat Buddharam London", "wat-buddharam-london",
     "Thai Theravada temple. Romford, London."),
    ("Wat Phra Singh UK", "wat-phra-singh-uk",
     "Thai Theravada temple and meditation centre, named after its parent temple in Chiang Mai. Runcorn, Cheshire."),
    ("Wat Phra Sri Sanphet UK", "wat-phra-sri-sanphet-uk",
     "Thai Theravada temple. Keynsham, near Bristol."),
    ("Dhammapadipa Temple", "dhammapadipa-temple",
     "Thai Theravada temple. Edinburgh."),
    ("Thai Buddharam Temple", "thai-buddharam-temple",
     "Thai Theravada temple supported by Thai and local volunteers. Aberdeen."),
]


def add_starter_monasteries():
    if Group.query.filter_by(kind="monastery").first():
        return
    for name, slug, description in STARTER_MONASTERIES:
        if not Group.query.filter_by(slug=slug).first():
            db.session.add(Group(name=name, slug=slug, kind="monastery",
                                 description=description, approved=True))
    db.session.commit()
