"""Serialize and filter the public movie catalog independently of MovieLens."""
import re
import unicodedata


def search_key(text):
    text = unicodedata.normalize("NFD", str(text or "").casefold().replace("đ", "d"))
    return "".join(char for char in text if not unicodedata.combining(char))


def catalog_poster(record):
    movie = record["movie"]
    return movie.get("poster_url") or movie.get("thumb_url")


def summary(record):
    movie = record["movie"]
    tmdb = movie.get("tmdb") or {}
    year = str(movie.get("year") or "")
    source_categories = movie.get("category", [])
    source_countries = movie.get("country", [])
    return {
        "key": record["key"], "movielens_id": record["movielens_id"],
        "title": movie["name"], "original_title": movie.get("origin_name"),
        "year": int(year) if re.fullmatch(r"[0-9]{4}", year) else None,
        "poster": catalog_poster(record),
        "backdrop": movie.get("thumb_url") or movie.get("poster_url"),
        "type": movie.get("type"), "genres": [g["name"] for g in source_categories],
        "countries": [c["name"] for c in source_countries],
        "quality": movie.get("quality"), "language": movie.get("lang"), "episode_label": movie.get("episode_current"),
        "watchable": bool(record["episodes"]), "has_trailer": bool(movie.get("trailer_url")),
        "tmdb_votes": tmdb.get("vote_count", 0), "featured": record["featured"], "hidden": record["hidden"],
    }


def matches(movie, q="", kind="", genre="", country="", year=None, available=False):
    return (all(term in search_key(f'{movie["title"]} {movie["original_title"] or ""}') for term in search_key(q).split())
            and (not kind or movie["type"] == kind)
            and (not genre or genre in movie["genres"])
            and (not country or country in movie["countries"])
            and (year is None or movie["year"] == year)
            and (not available or movie["watchable"]))
