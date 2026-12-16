from datetime import date, datetime, timedelta
import json
import os
import re
import secrets

from flask import Flask, Response, flash, redirect, render_template, request, session, url_for

from backend.api_client import BackendApiError, call_backend
from backend.lambda_handler import lambda_handler

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, template_folder=os.path.join(BASE_DIR, "templates"))
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config["TEMPLATES_AUTO_RELOAD"] = True

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# ---------------------------------------------------------------------------
# Movie Genres & Indian Cities Catalog
# ---------------------------------------------------------------------------

GENRES = [
    "Action",
    "Comedy",
    "Romance",
    "Thriller",
    "Horror",
    "Drama",
    "Sci-Fi",
    "Fantasy",
    "Adventure",
    "Animation",
    "Crime",
]

CITY_GROUPS = [
    {
        "region": "Metro Cities",
        "cities": ["Mumbai", "Delhi", "Bengaluru", "Hyderabad", "Chennai", "Kolkata", "Pune", "Ahmedabad"],
    },
    {
        "region": "South India",
        "cities": ["Kochi", "Vijayawada", "Visakhapatnam", "Coimbatore", "Mysuru", "Madurai", "Thiruvananthapuram", "Tirupati", "Warangal"],
    },
    {
        "region": "North, West & East India",
        "cities": ["Gurugram", "Noida", "Jaipur", "Chandigarh", "Lucknow", "Indore", "Surat", "Nagpur", "Bhubaneswar", "Patna", "Guwahati"],
    },
]

ALL_CITIES = [city for group in CITY_GROUPS for city in group["cities"]]

CITY_THEATRES = {
    "Mumbai": [
        {"name": "PVR ICON: Phoenix Palladium", "area": "Lower Parel", "screen": "IMAX Laser", "showtimes": ["10:15 AM", "01:45 PM", "05:15 PM", "08:45 PM"]},
        {"name": "INOX Megaplex: Inorbit Mall", "area": "Malad West", "screen": "INSIGNIA Dolby Atmos", "showtimes": ["11:00 AM", "02:30 PM", "06:15 PM", "09:45 PM"]},
        {"name": "Cinepolis: Fun Republic", "area": "Andheri West", "screen": "4DX 3D", "showtimes": ["12:15 PM", "03:45 PM", "07:30 PM", "10:45 PM"]},
    ],
    "Hyderabad": [
        {"name": "AMB Cinemas: Gachibowli", "area": "Gachibowli", "screen": "M-Cube Laser Atmos", "showtimes": ["10:00 AM", "01:30 PM", "05:00 PM", "08:30 PM"]},
        {"name": "Prasads Multiplex", "area": "Necklace Road", "screen": "PCX Large Screen", "showtimes": ["11:15 AM", "02:45 PM", "06:30 PM", "10:00 PM"]},
        {"name": "PVR: Next Galleria Mall", "area": "Panjagutta", "screen": "4K Dolby 7.1", "showtimes": ["10:45 AM", "02:15 PM", "05:45 PM", "09:15 PM"]},
    ],
    "Bengaluru": [
        {"name": "PVR Director's Cut: Forum Rex", "area": "Brigade Road", "screen": "IMAX 2D", "showtimes": ["10:30 AM", "02:00 PM", "05:30 PM", "09:00 PM"]},
        {"name": "INOX: Garuda Mall", "area": "Magrath Road", "screen": "INSIGNIA Atmos", "showtimes": ["11:30 AM", "03:00 PM", "06:45 PM", "10:15 PM"]},
        {"name": "Cinepolis: Orion Mall", "area": "Rajajinagar", "screen": "IMAX Laser", "showtimes": ["10:00 AM", "01:30 PM", "05:15 PM", "08:45 PM"]},
    ],
    "Delhi": [
        {"name": "PVR Priya: Vasant Vihar", "area": "Vasant Vihar", "screen": "IMAX with Laser", "showtimes": ["10:15 AM", "01:45 PM", "05:15 PM", "09:00 PM"]},
        {"name": "INOX: Nehru Place", "area": "Nehru Place", "screen": "INSIGNIA 4K", "showtimes": ["11:15 AM", "02:45 PM", "06:15 PM", "09:45 PM"]},
        {"name": "Cinepolis: DLF Avenue", "area": "Saket", "screen": "Dolby Atmos", "showtimes": ["12:00 PM", "03:30 PM", "07:15 PM", "10:30 PM"]},
    ],
    "Chennai": [
        {"name": "PVR Sathyam Cinemas", "area": "Royapettah", "screen": "RGP Atmos", "showtimes": ["10:00 AM", "01:30 PM", "05:00 PM", "08:30 PM"]},
        {"name": "Palazzo: Nexus Vijaya Mall", "area": "Vadapalani", "screen": "IMAX 2D", "showtimes": ["11:00 AM", "02:30 PM", "06:00 PM", "09:30 PM"]},
        {"name": "AGS Cinemas: T. Nagar", "area": "T. Nagar", "screen": "4K RGB Laser", "showtimes": ["10:30 AM", "02:00 PM", "05:45 PM", "09:15 PM"]},
    ],
    "Kolkata": [
        {"name": "INOX: South City Mall", "area": "Jadavpur", "screen": "IMAX Laser", "showtimes": ["10:30 AM", "02:00 PM", "05:30 PM", "09:00 PM"]},
        {"name": "PVR: Mani Square", "area": "EM Bypass", "screen": "4DX", "showtimes": ["11:30 AM", "03:00 PM", "06:30 PM", "10:00 PM"]},
        {"name": "Cinepolis: Acropolis Mall", "area": "Kasba", "screen": "Dolby Atmos", "showtimes": ["12:15 PM", "03:45 PM", "07:15 PM", "10:30 PM"]},
    ],
    "Pune": [
        {"name": "PVR ICON: Pavillion Mall", "area": "Senapati Bapat Rd", "screen": "IMAX 2D", "showtimes": ["10:15 AM", "01:45 PM", "05:15 PM", "08:45 PM"]},
        {"name": "INOX: Bund Garden", "area": "Camp", "screen": "INSIGNIA 4K", "showtimes": ["11:15 AM", "02:45 PM", "06:15 PM", "09:45 PM"]},
        {"name": "Cinepolis: Seasons Mall", "area": "Magarpatta", "screen": "4DX Atmos", "showtimes": ["12:00 PM", "03:30 PM", "07:00 PM", "10:30 PM"]},
    ],
    "Kochi": [
        {"name": "PVR: Lulu Mall", "area": "Edappally", "screen": "4DX / P[XL]", "showtimes": ["10:00 AM", "01:30 PM", "05:00 PM", "08:30 PM"]},
        {"name": "Cinepolis: Centre Square", "area": "MG Road", "screen": "IMAX 2D", "showtimes": ["11:15 AM", "02:45 PM", "06:15 PM", "09:45 PM"]},
        {"name": "Shenoys Cinemas", "area": "MG Road", "screen": "4K Dolby Atmos", "showtimes": ["10:30 AM", "02:00 PM", "05:45 PM", "09:15 PM"]},
    ],
    "Ahmedabad": [
        {"name": "PVR: Acropolis Mall", "area": "Thaltej", "screen": "4DX Atmos", "showtimes": ["10:30 AM", "02:00 PM", "05:30 PM", "09:00 PM"]},
        {"name": "Cinepolis: Nexus One", "area": "Vastrapur", "screen": "Dolby 7.1", "showtimes": ["11:30 AM", "03:00 PM", "06:30 PM", "10:00 PM"]},
        {"name": "INOX: Himalaya Mall", "area": "Drive In Rd", "screen": "2D Laser", "showtimes": ["12:15 PM", "03:45 PM", "07:15 PM", "10:30 PM"]},
    ],
    "Vijayawada": [
        {"name": "INOX: PVP Square Mall", "area": "MG Road", "screen": "4K Dolby Atmos", "showtimes": ["10:15 AM", "01:45 PM", "05:15 PM", "08:45 PM"]},
        {"name": "Capital Cinemas: Trendset", "area": "Benz Circle", "screen": "Dolby 7.1", "showtimes": ["11:00 AM", "02:30 PM", "06:00 PM", "09:30 PM"]},
        {"name": "PVR: Ripples Mall", "area": "Labbipet", "screen": "2D Laser", "showtimes": ["10:45 AM", "02:15 PM", "05:45 PM", "09:15 PM"]},
    ],
    "Visakhapatnam": [
        {"name": "INOX: Chitralayaa Mall", "area": "Jagadamba Junction", "screen": "4K Atmos", "showtimes": ["10:30 AM", "02:00 PM", "05:30 PM", "09:00 PM"]},
        {"name": "Cinepolis: Sreekanya", "area": "Gajuwaka", "screen": "Dolby 7.1", "showtimes": ["11:15 AM", "02:45 PM", "06:15 PM", "09:45 PM"]},
        {"name": "Sangam Sarat 4K", "area": "Dwaraka Nagar", "screen": "4K RGB Laser", "showtimes": ["10:00 AM", "01:30 PM", "05:00 PM", "08:30 PM"]},
    ],
}

# ---------------------------------------------------------------------------
# Complete Movie Catalog (Covering All 11 Genres & 4 Home Sections)
# ---------------------------------------------------------------------------

MOVIES = [
    {
        "slug": "kalki-2898-ad",
        "title": "Kalki 2898 AD",
        "tagline": "When darkness falls across the final city, a mythic prophecy awakens.",
        "genres": ["Sci-Fi", "Action", "Fantasy"],
        "language": "Telugu / Hindi",
        "duration": "3h 01m",
        "rating": "9.1",
        "votes": "384K",
        "certificate": "UA",
        "release_date": "27 Jun 2024",
        "format": "IMAX 2D / 3D",
        "sections": ["trending", "now_showing", "top_rated"],
        "hero": True,
        "hero_rank": "#1 Trending Across India",
        "director": "Nag Ashwin",
        "cast": "Prabhas, Amitabh Bachchan, Kamal Haasan, Deepika Padukone",
        "poster_theme": "theme-crimson-eclipse",
        "motif": "chakra",
        "description": (
            "In the dystopian metropolis of Kashi in 2898 AD, a mercenary bounty hunter crosses "
            "paths with an ancient guardian and a rebel resistance fighting to protect a life that "
            "holds the key to humanity's rebirth."
        ),
    },
    {
        "slug": "pushpa-2-the-rule",
        "title": "Pushpa 2: The Rule",
        "tagline": "Wildfire knows no borders. The syndicate bows to one name.",
        "genres": ["Action", "Crime", "Drama"],
        "language": "Telugu / Hindi",
        "duration": "3h 20m",
        "rating": "8.9",
        "votes": "412K",
        "certificate": "UA",
        "release_date": "05 Dec 2024",
        "format": "DOLBY ATMOS / 4DX",
        "sections": ["trending", "now_showing"],
        "hero": True,
        "hero_rank": "#2 Blockbuster Spotlight",
        "director": "Sukumar",
        "cast": "Allu Arjun, Rashmika Mandanna, Fahadh Faasil",
        "poster_theme": "theme-ember-scarlet",
        "motif": "crown",
        "description": (
            "Pushpa Raj takes his red sandalwood empire international while navigating treacherous "
            "political alliances and an explosive personal rivalry with SP Bhanwar Singh Shekhawat."
        ),
    },
    {
        "slug": "stree-2",
        "title": "Stree 2: Sarkate Ka Aatank",
        "tagline": "This time, the terror of Chanderi answers to no legend.",
        "genres": ["Horror", "Comedy"],
        "language": "Hindi",
        "duration": "2h 27m",
        "rating": "8.8",
        "votes": "295K",
        "certificate": "UA",
        "release_date": "15 Aug 2024",
        "format": "2D DIGITAL / ATMOS",
        "sections": ["trending", "now_showing", "top_rated"],
        "hero": True,
        "hero_rank": "#3 Audience Favorite",
        "director": "Amar Kaushik",
        "cast": "Rajkummar Rao, Shraddha Kapoor, Pankaj Tripathi, Aparshakti Khurana",
        "poster_theme": "theme-blood-moon",
        "motif": "lantern",
        "description": (
            "When a headless entity called Sarkata begins haunting the town of Chanderi, Vicky and "
            "his witty friends must reunite with a mysterious protector to outsmart the curse."
        ),
    },
    {
        "slug": "vikram",
        "title": "Vikram",
        "tagline": "Once a ghost, forever a hunter.",
        "genres": ["Action", "Thriller", "Crime"],
        "language": "Tamil / Hindi",
        "duration": "2h 55m",
        "rating": "9.3",
        "votes": "358K",
        "certificate": "UA",
        "release_date": "03 Jun 2022",
        "format": "4K LASER / DOLBY 7.1",
        "sections": ["trending", "top_rated", "now_showing"],
        "hero": False,
        "hero_rank": "",
        "director": "Lokesh Kanagaraj",
        "cast": "Kamal Haasan, Vijay Sethupathi, Fahadh Faasil",
        "poster_theme": "theme-noir-laser",
        "motif": "crosshair",
        "description": (
            "An elite black-ops specialist investigates a string of masked assassinations, pulling "
            "him into a high-stakes war against a ruthless narcotics cartel and ghosts from his own past."
        ),
    },
    {
        "slug": "sita-ramam",
        "title": "Sita Ramam",
        "tagline": "A timeless promise sealed across borders and decades.",
        "genres": ["Romance", "Drama"],
        "language": "Telugu / Malayalam",
        "duration": "2h 43m",
        "rating": "9.4",
        "votes": "246K",
        "certificate": "U",
        "release_date": "05 Aug 2022",
        "format": "2D DOLBY ATMOS",
        "sections": ["top_rated", "now_showing"],
        "hero": False,
        "hero_rank": "",
        "director": "Hanu Raghavapudi",
        "cast": "Dulquer Salmaan, Mrunal Thakur, Rashmika Mandanna",
        "poster_theme": "theme-velvet-rose",
        "motif": "letter",
        "description": (
            "Twenty years after an unforgettable winter in Kashmir, a determined student sets out "
            "across India to deliver a soldier's final handwritten letter to his beloved Sita Mahalakshmi."
        ),
    },
    {
        "slug": "manjummel-boys",
        "title": "Manjummel Boys",
        "tagline": "No friend gets left behind in the dark.",
        "genres": ["Adventure", "Thriller", "Drama"],
        "language": "Malayalam",
        "duration": "2h 15m",
        "rating": "9.2",
        "votes": "210K",
        "certificate": "U",
        "release_date": "22 Feb 2024",
        "format": "2D DIGITAL",
        "sections": ["now_showing", "top_rated"],
        "hero": False,
        "hero_rank": "",
        "director": "Chidambaram",
        "cast": "Soubin Shahir, Sreenath Bhasi, Balu Varghese",
        "poster_theme": "theme-abyss-flare",
        "motif": "cavern",
        "description": (
            "A carefree vacation to Kodaikanal becomes an extraordinary survival mission when a group "
            "of lifelong friends refuses to abandon one of their own trapped inside the Guna Caves."
        ),
    },
    {
        "slug": "spider-man-across-the-spider-verse",
        "title": "Spider-Man: Across the Spider-Verse",
        "tagline": "One hero dares to rewrite destiny across every dimension.",
        "genres": ["Animation", "Action", "Adventure", "Sci-Fi"],
        "language": "English / Hindi",
        "duration": "2h 20m",
        "rating": "9.3",
        "votes": "420K",
        "certificate": "U",
        "release_date": "02 Jun 2023",
        "format": "IMAX 2D / 4DX",
        "sections": ["top_rated", "now_showing"],
        "hero": False,
        "hero_rank": "",
        "director": "Joaquim Dos Santos, Kemp Powers",
        "cast": "Shameik Moore, Hailee Steinfeld, Oscar Isaac",
        "poster_theme": "theme-neon-prism",
        "motif": "prism",
        "description": (
            "Thrown into an infinite multiverse of Spider-Heroes, Miles Morales clashes with the "
            "Spider-Society over how far a hero must go to save the people they love."
        ),
    },
    {
        "slug": "premalu",
        "title": "Premalu",
        "tagline": "Love, laughter, and chaotic detours in the City of Pearls.",
        "genres": ["Romance", "Comedy"],
        "language": "Malayalam / Telugu",
        "duration": "2h 36m",
        "rating": "8.8",
        "votes": "176K",
        "certificate": "U",
        "release_date": "09 Feb 2024",
        "format": "2D DIGITAL",
        "sections": ["now_showing", "trending"],
        "hero": False,
        "hero_rank": "",
        "director": "Girish A. D.",
        "cast": "Naslen K. Gafoor, Mamitha Baiju, Sangeeth Prathap",
        "poster_theme": "theme-ruby-spark",
        "motif": "heart",
        "description": (
            "Moving to Hyderabad for GATE coaching, carefree Sachin falls head over heels for "
            "ambitious software engineer Reenu, triggering a hilarious comedy of modern romance."
        ),
    },
    {
        "slug": "tumbbad",
        "title": "Tumbbad",
        "tagline": "The vault remembers every drop of greed.",
        "genres": ["Horror", "Fantasy", "Thriller"],
        "language": "Hindi / Marathi",
        "duration": "1h 44m",
        "rating": "9.1",
        "votes": "265K",
        "certificate": "A",
        "release_date": "12 Oct 2018",
        "format": "4K REMASTERED",
        "sections": ["top_rated", "now_showing"],
        "hero": False,
        "hero_rank": "",
        "director": "Rahi Anil Barve",
        "cast": "Sohum Shah, Jyoti Malshe, Anita Date",
        "poster_theme": "theme-cursed-vault",
        "motif": "vault",
        "description": (
            "In a rain-drenched ancestral estate, Vinayak discovers a hidden shrine guarded by a "
            "cursed deity, paying an escalating price for every coin of forbidden gold."
        ),
    },
    {
        "slug": "mahavatar-narsimha",
        "title": "Mahavatar Narsimha",
        "tagline": "Mythic devotion rises in breathtaking animated spectacle.",
        "genres": ["Animation", "Fantasy", "Adventure"],
        "language": "Hindi / Telugu / Kannada",
        "duration": "2h 10m",
        "rating": "9.2",
        "votes": "154K",
        "certificate": "U",
        "release_date": "25 Jul 2025",
        "format": "3D / DOLBY ATMOS",
        "sections": ["top_rated", "now_showing"],
        "hero": False,
        "hero_rank": "",
        "director": "Ashwin Kumar",
        "cast": "Aditya Raj Sharma, Haripriya Matta, Sanket Jaiswal",
        "poster_theme": "theme-sacred-flame",
        "motif": "flame",
        "description": (
            "Crafted in sweeping 3D animation, young Prahlada's unwavering faith stands tall against "
            "tyranny until cosmic justice shatters the palace pillars at twilight."
        ),
    },
    {
        "slug": "kantara-chapter-1",
        "title": "Kantara: Chapter 1",
        "tagline": "Before the legend echoed, the forest bled with sacred fire.",
        "genres": ["Action", "Fantasy", "Drama"],
        "language": "Kannada / Hindi",
        "duration": "2h 48m",
        "rating": "9.0",
        "votes": "310K",
        "certificate": "UA",
        "release_date": "02 Oct 2026",
        "format": "IMAX 2D / DOLBY ATMOS",
        "sections": ["coming_soon", "trending"],
        "hero": False,
        "hero_rank": "",
        "director": "Rishab Shetty",
        "cast": "Rishab Shetty, Sapthami Gowda",
        "poster_theme": "theme-sacred-flame",
        "motif": "flame",
        "description": (
            "Journey back centuries into coastal Karnataka to witness the fierce origin of the "
            "ancestral guardians, tribal lore, and divine retribution."
        ),
    },
    {
        "slug": "dune-messiah",
        "title": "Dune: Messiah",
        "tagline": "Every empire pays the price of its prophet.",
        "genres": ["Sci-Fi", "Adventure", "Drama"],
        "language": "English / Hindi",
        "duration": "2h 52m",
        "rating": "9.0",
        "votes": "289K",
        "certificate": "UA",
        "release_date": "18 Dec 2026",
        "format": "IMAX LASER 3D",
        "sections": ["coming_soon"],
        "hero": False,
        "hero_rank": "",
        "director": "Denis Villeneuve",
        "cast": "Timothee Chalamet, Zendaya, Rebecca Ferguson",
        "poster_theme": "theme-crimson-eclipse",
        "motif": "eclipse",
        "description": (
            "Twelve years into his galactic rule from Arrakis, Paul Atreides faces political "
            "conspiracy from within his own court and the shattering burden of foresight."
        ),
    },
    {
        "slug": "hera-pheri-3",
        "title": "Hera Pheri 3",
        "tagline": "Three legends. One wrong number. Maximum chaos.",
        "genres": ["Comedy", "Crime"],
        "language": "Hindi",
        "duration": "2h 22m",
        "rating": "8.7",
        "votes": "230K",
        "certificate": "UA",
        "release_date": "14 Feb 2027",
        "format": "2D DIGITAL",
        "sections": ["coming_soon"],
        "hero": False,
        "hero_rank": "",
        "director": "Priyadarshan",
        "cast": "Akshay Kumar, Suniel Shetty, Paresh Rawal",
        "poster_theme": "theme-ruby-spark",
        "motif": "crown",
        "description": (
            "Raju, Shyam, and Baburao are back in a globe-trotting diamond mix-up where every "
            "get-rich-quick scheme goes hilariously off the rails."
        ),
    },
    {
        "slug": "spirit",
        "title": "Spirit",
        "tagline": "No badge. No mercy. Only the truth survives.",
        "genres": ["Crime", "Thriller", "Action"],
        "language": "Telugu / Hindi",
        "duration": "2h 50m",
        "rating": "8.9",
        "votes": "275K",
        "certificate": "UA",
        "release_date": "26 Mar 2027",
        "format": "IMAX 2D / ATMOS",
        "sections": ["coming_soon", "trending"],
        "hero": False,
        "hero_rank": "",
        "director": "Sandeep Reddy Vanga",
        "cast": "Prabhas, Kareena Kapoor Khan",
        "poster_theme": "theme-noir-laser",
        "motif": "crosshair",
        "description": (
            "A disgraced former IPS officer wages an uncompromising war against a transnational "
            "crime syndicate while battling the ghosts of a case that ruined his career."
        ),
    },
]

SEAT_TIERS = [
    {"row": "A", "tier": "VIP Recliner", "price": 450, "occupied": ["A3", "A4"]},
    {"row": "B", "tier": "Executive Prime", "price": 280, "occupied": ["B5", "B6"]},
    {"row": "C", "tier": "Executive Prime", "price": 280, "occupied": ["C2", "C7"]},
    {"row": "D", "tier": "Executive Prime", "price": 280, "occupied": ["D4", "D5"]},
    {"row": "E", "tier": "Classic", "price": 180, "occupied": ["E1", "E8"]},
    {"row": "F", "tier": "Classic", "price": 180, "occupied": ["F3", "F4", "F6"]},
    {"row": "G", "tier": "Classic", "price": 180, "occupied": ["G2", "G5"]},
]
SEAT_COLUMNS = [1, 2, 3, 4, 5, 6, 7, 8]
DEFAULT_SELECTED_SEATS = ["C5", "C6"]


def _get_active_user_email():
    """Return the signed-in user's email or a persistent guest identifier for this session."""
    user_email = session.get("user_email")
    if user_email:
        return user_email
    guest_id = session.get("guest_id")
    if not guest_id:
        guest_id = f"guest_{secrets.token_hex(6)}@guest.moviemagic.local"
        session["guest_id"] = guest_id
    return guest_id


def get_movie_by_slug(slug):
    """Find a movie dictionary by slug, falling back to the first movie if not found."""
    if not slug:
        return MOVIES[0]
    cleaned = slug.strip().lower()
    for movie in MOVIES:
        if movie["slug"] == cleaned or movie["title"].lower() == cleaned:
            return movie
    return MOVIES[0]


def get_theatres_for_city(city):
    """Return multiplex theatres for any selected Indian city."""
    if city in CITY_THEATRES:
        return CITY_THEATRES[city]
    return [
        {"name": f"PVR Cinemas: {city} Central", "area": "City Center", "screen": "IMAX 2D", "showtimes": ["10:30 AM", "02:00 PM", "05:30 PM", "09:00 PM"]},
        {"name": f"INOX Megaplex: {city} Mall", "area": "Main Square", "screen": "Dolby Atmos", "showtimes": ["11:15 AM", "02:45 PM", "06:15 PM", "09:45 PM"]},
        {"name": f"Cinepolis: {city} Plaza", "area": "Ring Road", "screen": "4K Dolby 7.1", "showtimes": ["12:00 PM", "03:30 PM", "07:00 PM", "10:15 PM"]},
    ]


def get_booking_dates():
    """Return three formatted upcoming booking dates."""
    today = date.today()
    labels = ["Today", "Tomorrow", (today + timedelta(days=2)).strftime("%a")]
    return [
        {
            "value": (today + timedelta(days=i)).strftime("%d %b %Y"),
            "label": f"{labels[i]}, {(today + timedelta(days=i)).strftime('%d %b')}",
        }
        for i in range(3)
    ]


def seat_price_for_code(seat_code):
    """Look up the INR ticket price and tier name for a seat code like 'C5'."""
    if not seat_code:
        return 280, "Executive Prime"
    row_letter = seat_code[0].upper()
    for tier in SEAT_TIERS:
        if tier["row"] == row_letter:
            return tier["price"], tier["tier"]
    return 280, "Executive Prime"


@app.context_processor
def inject_global_context():
    """Expose shared navigation data, genres, and selected Indian city to all templates."""
    selected_city = session.get("selected_city", "Hyderabad")
    if selected_city not in ALL_CITIES:
        selected_city = "Hyderabad"
    return {
        "all_genres": GENRES,
        "city_groups": CITY_GROUPS,
        "all_cities": ALL_CITIES,
        "selected_city": selected_city,
    }


@app.route("/set-city")
def set_city():
    """Update the user's selected Indian city and return to the referring page."""
    city = request.args.get("city", "").strip()
    if city in ALL_CITIES:
        session["selected_city"] = city
        flash(f"Location updated to {city}.", "success")
    next_page = request.args.get("next", "/")
    if not next_page.startswith("/"):
        next_page = "/"
    return redirect(next_page)


@app.route("/")
def home():
    """Render the Movie Magic homepage with hero spotlight, search, genres, and curated rows."""
    city_param = request.args.get("city", "").strip()
    if city_param in ALL_CITIES:
        session["selected_city"] = city_param

    hero_movies = [m for m in MOVIES if m.get("hero")]
    trending_movies = [m for m in MOVIES if "trending" in m["sections"]][:4]
    now_showing_movies = [m for m in MOVIES if "now_showing" in m["sections"]][:8]
    coming_soon_movies = [m for m in MOVIES if "coming_soon" in m["sections"]][:4]
    top_rated_movies = [m for m in MOVIES if "top_rated" in m["sections"]][:4]

    return render_template(
        "index.html",
        active_nav="home",
        hero_movies=hero_movies,
        trending_movies=trending_movies,
        now_showing_movies=now_showing_movies,
        coming_soon_movies=coming_soon_movies,
        top_rated_movies=top_rated_movies,
    )


@app.route("/movies")
def movies():
    """Search and filter movies by title, Indian city, genre, language, and category."""
    query = request.args.get("query", "").strip()
    genre = request.args.get("genre", "").strip()
    language = request.args.get("language", "").strip()
    section = request.args.get("section", "").strip()
    city = request.args.get("city", "").strip()

    if city in ALL_CITIES:
        session["selected_city"] = city

    filtered = list(MOVIES)
    if query:
        q = query.lower()
        filtered = [
            m for m in filtered
            if q in m["title"].lower()
            or q in m["language"].lower()
            or q in m["director"].lower()
            or any(q in g.lower() for g in m["genres"])
        ]
    if genre:
        filtered = [m for m in filtered if genre in m["genres"]]
    if language:
        filtered = [m for m in filtered if language.lower() in m["language"].lower()]
    if section:
        filtered = [m for m in filtered if section in m["sections"]]

    languages = ["Telugu", "Hindi", "Tamil", "Malayalam", "Kannada", "English"]
    return render_template(
        "movies.html",
        active_nav="movies",
        movies=filtered,
        query=query,
        active_genre=genre,
        active_language=language,
        active_section=section,
        languages=languages,
    )


@app.route("/movie/<slug>")
def movie_details(slug):
    """Render full movie details with backdrop, poster, metadata, synopsis, and Book Tickets CTA."""
    movie = get_movie_by_slug(slug)
    related = [
        m for m in MOVIES
        if m["slug"] != movie["slug"] and any(g in movie["genres"] for g in m["genres"])
    ][:4]
    theatres = get_theatres_for_city(session.get("selected_city", "Hyderabad"))
    return render_template(
        "movie_details.html",
        active_nav="movies",
        movie=movie,
        related_movies=related,
        theatres=theatres,
    )


@app.route("/book", methods=["GET", "POST"])
def book():
    """Handle city, theatre, showtime, and DynamoDB-backed seat booking."""
    if request.method == "POST":
        movie_slug = request.form.get("movie", MOVIES[0]["slug"])
        movie = get_movie_by_slug(movie_slug)
        city = request.form.get("city", session.get("selected_city", "Hyderabad"))
        if city not in ALL_CITIES:
            city = "Hyderabad"
        session["selected_city"] = city

        theatres = get_theatres_for_city(city)
        theatre_name = request.form.get("theatre", theatres[0]["name"])
        matched_theatre = next((t for t in theatres if t["name"] == theatre_name), theatres[0])

        show_date = request.form.get("show_date", get_booking_dates()[0]["value"])
        showtime = request.form.get("showtime", matched_theatre["showtimes"][0])
        selected_seats = request.form.getlist("seats")

        occupied_base = {seat for tier in SEAT_TIERS for seat in tier["occupied"]}
        valid_seats = [s.strip().upper() for s in selected_seats if s.strip().upper() not in occupied_base]

        if not valid_seats:
            flash("Please select at least one available seat to confirm your booking.", "error")
            return redirect(
                url_for(
                    "book",
                    movie=movie["slug"],
                    city=city,
                    theatre=matched_theatre["name"],
                    showtime=showtime,
                    show_date=show_date,
                )
            )

        subtotal = sum(seat_price_for_code(s)[0] for s in valid_seats)
        convenience_fee = round(subtotal * 0.10)
        total_paid = subtotal + convenience_fee

        try:
            result = call_backend(
                "POST",
                "/api/bookings",
                payload={
                    "user_email": _get_active_user_email(),
                    "movie_slug": movie["slug"],
                    "movie_title": movie["title"],
                    "format": movie["format"].split("/")[0].strip(),
                    "city": city,
                    "theatre": matched_theatre["name"],
                    "screen": matched_theatre["screen"],
                    "show_date": show_date,
                    "showtime": showtime,
                    "seats": valid_seats,
                    "ticket_subtotal": subtotal,
                    "convenience_fee": convenience_fee,
                    "total_paid": total_paid,
                },
            )
        except BackendApiError as exc:
            flash(str(exc), "error")
            return redirect(
                url_for(
                    "book",
                    movie=movie["slug"],
                    city=city,
                    theatre=matched_theatre["name"],
                    showtime=showtime,
                    show_date=show_date,
                )
            )

        booking_record = result["booking"]
        session["latest_booking_id"] = booking_record["booking_id"]
        flash(f"Tickets confirmed! Booking ID: {booking_record['booking_id']}", "success")
        return redirect(url_for("booking_confirmation", booking_id=booking_record["booking_id"]))

    movie_param = request.args.get("movie", MOVIES[0]["slug"])
    movie = get_movie_by_slug(movie_param)

    city = request.args.get("city", session.get("selected_city", "Hyderabad")).strip()
    if city not in ALL_CITIES:
        city = "Hyderabad"
    session["selected_city"] = city

    theatres = get_theatres_for_city(city)
    selected_theatre_name = request.args.get("theatre", theatres[0]["name"])
    selected_theatre = next((t for t in theatres if t["name"] == selected_theatre_name), theatres[0])

    selected_showtime = request.args.get("showtime", selected_theatre["showtimes"][1])
    booking_dates = get_booking_dates()
    selected_date = request.args.get("show_date", booking_dates[0]["value"])

    dynamo_occupied = set()
    try:
        seat_data = call_backend(
            "GET",
            "/api/shows/seats",
            query_params={
                "movie_slug": movie["slug"],
                "city": city,
                "theatre": selected_theatre["name"],
                "show_date": selected_date,
                "showtime": selected_showtime,
            },
        )
        dynamo_occupied = set(seat_data.get("occupied_seats", []))
    except BackendApiError as exc:
        flash(f"Live seat sync notice: {exc}", "info")

    seat_tiers_for_show = [
        {
            "row": tier["row"],
            "tier": tier["tier"],
            "price": tier["price"],
            "occupied": sorted(set(tier["occupied"]) | dynamo_occupied),
        }
        for tier in SEAT_TIERS
    ]
    all_occupied = {seat for tier in seat_tiers_for_show for seat in tier["occupied"]}
    default_selected = [seat for seat in DEFAULT_SELECTED_SEATS if seat not in all_occupied]

    return render_template(
        "booking.html",
        active_nav="book",
        movie=movie,
        all_movies=MOVIES,
        city=city,
        theatres=theatres,
        selected_theatre=selected_theatre,
        selected_showtime=selected_showtime,
        booking_dates=booking_dates,
        seat_tiers=seat_tiers_for_show,
        seat_columns=SEAT_COLUMNS,
        default_selected=default_selected,
    )


@app.route("/booking-confirmation")
def booking_confirmation():
    """Display the confirmed digital ticket pass retrieved from DynamoDB."""
    user_email = _get_active_user_email()
    booking_id = request.args.get("booking_id") or session.get("latest_booking_id")
    booking = None

    try:
        if booking_id:
            data = call_backend(
                "GET",
                f"/api/bookings/{booking_id}",
                query_params={"user_email": user_email},
            )
            booking = data.get("booking")
        else:
            data = call_backend("GET", "/api/bookings", query_params={"user_email": user_email})
            bookings = data.get("bookings", [])
            booking = bookings[0] if bookings else None
    except BackendApiError as exc:
        flash(str(exc), "error")
        return redirect(url_for("my_bookings"))

    if not booking:
        flash("No booking found. Select a movie to reserve seats.", "info")
        return redirect(url_for("my_bookings"))

    movie = get_movie_by_slug(booking["movie_slug"])
    return render_template(
        "booking_confirmation.html",
        active_nav="bookings",
        booking=booking,
        movie=movie,
    )


@app.route("/my-bookings")
def my_bookings():
    """Retrieve and display confirmed bookings for the user from DynamoDB."""
    user_email = _get_active_user_email()
    bookings = []
    try:
        data = call_backend("GET", "/api/bookings", query_params={"user_email": user_email})
        bookings = data.get("bookings", [])
    except BackendApiError as exc:
        flash(str(exc), "error")

    movies_by_slug = {m["slug"]: m for m in MOVIES}
    return render_template(
        "my_bookings.html",
        active_nav="bookings",
        bookings=bookings,
        movies_by_slug=movies_by_slug,
    )


@app.route("/profile", methods=["GET", "POST"])
def profile():
    """Display and update the user profile stored in DynamoDB."""
    user_email = session.get("user_email")

    if request.method == "POST":
        if not user_email:
            flash("Please log in to save profile preferences.", "info")
            return redirect(url_for("login"))

        full_name = request.form.get("full_name", "").strip()
        phone = request.form.get("phone", "").strip()
        city = request.form.get("city", "Hyderabad").strip()
        fav_genres = request.form.getlist("favorite_genres")

        try:
            result = call_backend(
                "PUT",
                "/api/profile",
                payload={
                    "email": user_email,
                    "full_name": full_name,
                    "phone": phone,
                    "city": city if city in ALL_CITIES else "Hyderabad",
                    "favorite_genres": fav_genres,
                },
            )
            updated_user = result.get("user", {})
            if updated_user.get("full_name"):
                session["user_name"] = updated_user["full_name"]
            if updated_user.get("city") in ALL_CITIES:
                session["selected_city"] = updated_user["city"]
            flash("Profile preferences updated successfully.", "success")
        except BackendApiError as exc:
            flash(str(exc), "error")
        return redirect(url_for("profile"))

    user_data = None
    booking_count = 0
    if user_email:
        try:
            profile_res = call_backend("GET", "/api/profile", query_params={"email": user_email})
            user_data = profile_res.get("user")
            bookings_res = call_backend("GET", "/api/bookings", query_params={"user_email": user_email})
            booking_count = len(bookings_res.get("bookings", []))
        except BackendApiError as exc:
            flash(str(exc), "error")

    return render_template(
        "profile.html",
        active_nav="profile",
        user=user_data,
        booking_count=booking_count,
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register a new user via the AWS Lambda / DynamoDB backend API."""
    if session.get("user_email"):
        flash("You are already signed in.", "info")
        return redirect(url_for("profile"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        city = request.form.get("city", "Hyderabad").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        form_data = {"full_name": full_name, "email": email, "phone": phone, "city": city}

        if len(full_name) < 2:
            flash("Please enter your full name (at least 2 characters).", "error")
            return render_template("register.html", active_nav="register", form_data=form_data)

        if not EMAIL_PATTERN.match(email):
            flash("Please enter a valid email address.", "error")
            return render_template("register.html", active_nav="register", form_data=form_data)

        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "error")
            return render_template("register.html", active_nav="register", form_data=form_data)

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("register.html", active_nav="register", form_data=form_data)

        try:
            result = call_backend(
                "POST",
                "/api/auth/register",
                payload={
                    "full_name": full_name,
                    "email": email,
                    "phone": phone,
                    "city": city if city in ALL_CITIES else "Hyderabad",
                    "password": password,
                },
            )
        except BackendApiError as exc:
            flash(str(exc), "error")
            return render_template("register.html", active_nav="register", form_data=form_data)

        user = result["user"]
        session["user_email"] = user["email"]
        session["user_name"] = user["full_name"]
        if user.get("city") in ALL_CITIES:
            session["selected_city"] = user["city"]

        flash(f"Welcome to Movie Magic, {user['full_name']}! Your account is ready.", "success")
        return redirect(url_for("home"))

    return render_template("register.html", active_nav="register", form_data={})


@app.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate a user via the AWS Lambda / DynamoDB backend API and start a session."""
    if session.get("user_email"):
        flash("You are already signed in.", "info")
        return redirect(url_for("profile"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        try:
            result = call_backend(
                "POST",
                "/api/auth/login",
                payload={"email": email, "password": password},
            )
        except BackendApiError as exc:
            flash(str(exc), "error")
            return render_template("login.html", active_nav="login", email=email)

        user = result["user"]
        session["user_email"] = user["email"]
        session["user_name"] = user["full_name"]
        if user.get("city") in ALL_CITIES:
            session["selected_city"] = user["city"]

        flash(f"Welcome back, {user['full_name']}!", "success")
        return redirect(url_for("home"))

    return render_template("login.html", active_nav="login", email="")


@app.route("/logout")
def logout():
    """Clear user identity from session while preserving city selection."""
    saved_city = session.get("selected_city", "Hyderabad")
    session.clear()
    session["selected_city"] = saved_city
    flash("You have been signed out.", "info")
    return redirect(url_for("home"))


@app.route("/api/<path:subpath>", methods=["GET", "POST", "PUT", "OPTIONS"])
def api_proxy(subpath):
    """Expose JSON backend API endpoints directly on Flask via the Lambda handler."""
    event = {
        "httpMethod": request.method,
        "path": f"/api/{subpath}",
        "queryStringParameters": request.args.to_dict(),
        "body": request.get_data(as_text=True),
    }
    lambda_res = lambda_handler(event, None)
    return Response(
        response=lambda_res.get("body", "{}"),
        status=int(lambda_res.get("statusCode", 200)),
        mimetype="application/json",
    )


@app.route("/health")
def health_check():
    """Health check endpoint."""
    return {"status": "ok", "app": "Movie Magic"}, 200


if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", 5000))
    app.run(host=host, port=port, debug=debug_mode)
