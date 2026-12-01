"""Profile pictures and cover photos."""
from io import BytesIO

from PIL import Image

from models import Block, Photo, User, db
from tests.test_app import app, client, login, make_user  # noqa: F401  (pytest fixtures)


def picture(size=(800, 600), fmt="JPEG", gps=False):
    """A made-up photo, as a phone would upload it."""
    out = BytesIO()
    image = Image.new("RGB", size, "orange")
    exif = Image.Exif()
    if gps:
        exif[0x8825] = {2: (51.0, 30.0, 0.0)}  # GPS latitude
    image.save(out, fmt, exif=exif.tobytes() if gps else b"")
    out.seek(0)
    return out


def upload(client, kind="avatar", file=None, name="me.jpg"):
    return client.post("/profile/photo", data={"kind": kind, "photo": (file or picture(), name)},
                       content_type="multipart/form-data")


def test_upload_shrinks_and_shows_the_avatar(client):
    me = make_user("Ananda")
    login(client, me)
    upload(client)
    me = db.session.get(User, me.id)
    stored = Image.open(BytesIO(db.session.get(Photo, me.avatar_id).data))
    assert stored.format == "JPEG" and stored.size == (256, 256)
    assert f"/photo/{me.avatar_id}.jpg".encode() in client.get(f"/u/{me.id}").data
    response = client.get(f"/photo/{me.avatar_id}.jpg")
    assert response.status_code == 200 and response.mimetype == "image/jpeg"


def test_cover_photo_is_wide(client):
    me = make_user("Ananda")
    login(client, me)
    upload(client, kind="cover", file=picture(fmt="PNG"), name="me.png")
    me = db.session.get(User, me.id)
    assert Image.open(BytesIO(db.session.get(Photo, me.cover_id).data)).size == (1200, 400)


def test_location_hidden_in_the_photo_is_removed(client):
    me = make_user("Ananda")
    login(client, me)
    upload(client, file=picture(gps=True))
    stored = Image.open(BytesIO(db.session.get(Photo, db.session.get(User, me.id).avatar_id).data))
    assert not stored.getexif()


def test_phone_sized_photo_is_accepted(client):
    me = make_user("Ananda")
    login(client, me)
    big = BytesIO(picture(size=(4000, 3000)).read() + b"\0" * 3 * 1024 * 1024)  # over the 1 MB form cap
    upload(client, file=big)
    assert db.session.get(User, me.id).avatar_id


def test_too_big_or_not_a_picture_is_refused_politely(client):
    me = make_user("Ananda")
    login(client, me)
    page = upload(client, file=BytesIO(b"not a picture"), name="virus.exe")
    assert page.status_code == 302
    page = upload(client, file=BytesIO(b"\0" * 11 * 1024 * 1024))
    assert page.status_code == 302
    assert Photo.query.count() == 0


def test_replacing_and_removing_keep_one_photo(client):
    me = make_user("Ananda")
    login(client, me)
    upload(client)
    upload(client)
    assert Photo.query.count() == 1
    client.post("/profile/photo", data={"kind": "avatar", "remove": "1"})
    assert Photo.query.count() == 0 and db.session.get(User, me.id).avatar_id is None


def test_photos_are_members_only_and_respect_blocks(client):
    me, other = make_user("Ananda"), make_user("Sariputta")
    login(client, me)
    upload(client)
    photo_url = f"/photo/{db.session.get(User, me.id).avatar_id}.jpg"
    client.post("/logout")
    assert client.get(photo_url).status_code == 302  # sent to log in
    db.session.add(Block(blocker_id=me.id, blocked_id=other.id))
    db.session.commit()
    login(client, other)
    assert client.get(photo_url).status_code == 404


def test_deleting_an_account_deletes_its_photos(client):
    me = make_user("Ananda")
    login(client, me)
    upload(client)
    upload(client, kind="cover")
    client.post("/account/delete", data={"password": "password123"})
    assert Photo.query.count() == 0


def test_admin_can_remove_someone_elses_photos(client):
    admin, me = make_user("Admin", admin=True), make_user("Ananda")
    login(client, me)
    upload(client)
    client.post("/logout")
    login(client, admin)
    client.post(f"/admin/users/{me.id}/clear_photos")
    assert Photo.query.count() == 0 and db.session.get(User, me.id).avatar_id is None
