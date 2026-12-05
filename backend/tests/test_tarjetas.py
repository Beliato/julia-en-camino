"""Tarjetas escritas a mano, fotografiadas."""

from app.models.tarjeta import Tarjeta


def _crear(client, auth_headers, **datos):
    return client.post("/tarjetas", json=datos, headers=auth_headers)


class TestPrivacidad:
    """Son mensajes que alguien les escribio a ellos: ninguna ruta es
    publica."""

    def test_listar_exige_login(self, client):
        assert client.get("/tarjetas").status_code == 403

    def test_crear_exige_login(self, client):
        assert client.post("/tarjetas", json={}).status_code == 403

    def test_personas_exige_login(self, client):
        assert client.get("/tarjetas/personas").status_code == 403


class TestCrearYEditar:
    def test_nace_vacia(self, client, auth_headers):
        """Se crea al elegir la foto; el nombre y el mensaje vienen despues."""
        r = _crear(client, auth_headers)
        assert r.status_code == 201
        cuerpo = r.json()
        assert cuerpo["persona"] == ""
        assert cuerpo["mensaje"] is None
        assert cuerpo["imagen_url"] is None
        assert cuerpo["fecha"]

    def test_se_completa_despues(self, client, auth_headers):
        creada = _crear(client, auth_headers).json()
        r = client.patch(
            f"/tarjetas/{creada['id']}",
            json={"persona": "  Tia Ana  ", "mensaje": "  Bienvenida Julia  "},
            headers=auth_headers,
        )
        assert r.json()["persona"] == "Tia Ana"
        assert r.json()["mensaje"] == "Bienvenida Julia"

    def test_el_nombre_puede_quedar_vacio(self, client, auth_headers):
        """Hay tarjetas sin firmar, y no reconocer la letra es normal."""
        creada = _crear(client, auth_headers, persona="Quien sea").json()
        r = client.patch(
            f"/tarjetas/{creada['id']}", json={"persona": "   "}, headers=auth_headers
        )
        assert r.json()["persona"] == ""

    def test_vaciar_el_mensaje_lo_borra(self, client, auth_headers):
        creada = _crear(client, auth_headers, mensaje="Algo").json()
        r = client.patch(
            f"/tarjetas/{creada['id']}", json={"mensaje": "   "}, headers=auth_headers
        )
        assert r.json()["mensaje"] is None

    def test_editar_una_que_no_existe(self, client, auth_headers):
        r = client.patch("/tarjetas/9999", json={}, headers=auth_headers)
        assert r.status_code == 404


class TestListar:
    def test_las_mas_nuevas_primero(self, client, auth_headers):
        """Se cargan por tandas despues de cada evento."""
        _crear(client, auth_headers, persona="Vieja", fecha="2026-01-01")
        _crear(client, auth_headers, persona="Nueva", fecha="2026-11-01")
        nombres = [
            t["persona"] for t in client.get("/tarjetas", headers=auth_headers).json()
        ]
        assert nombres[0] == "Nueva"

    def test_filtra_por_persona(self, client, auth_headers):
        _crear(client, auth_headers, persona="Tia Ana")
        _crear(client, auth_headers, persona="Prima Sofia")
        r = client.get("/tarjetas", params={"persona": "ana"}, headers=auth_headers)
        assert [t["persona"] for t in r.json()] == ["Tia Ana"]

    def test_las_personas_alimentan_el_autocompletado(self, client, auth_headers):
        _crear(client, auth_headers, persona="Tia Ana")
        _crear(client, auth_headers, persona="Tia Ana")
        _crear(client, auth_headers, persona="")
        r = client.get("/tarjetas/personas", headers=auth_headers)
        # Sin repetidos y sin las que quedaron sin firmar.
        assert r.json() == ["Tia Ana"]


class TestBorrar:
    def test_borra_la_tarjeta(self, client, auth_headers, db):
        creada = _crear(client, auth_headers).json()
        assert (
            client.delete(f"/tarjetas/{creada['id']}", headers=auth_headers).status_code
            == 204
        )
        assert db.query(Tarjeta).filter(Tarjeta.id == creada["id"]).first() is None


class TestFoto:
    def test_la_key_de_otra_tarjeta_no_se_acepta(self, client, auth_headers):
        """Sin esto, confirmando una key ajena se podria apuntar la foto de
        una tarjeta a la de otra."""
        una = _crear(client, auth_headers).json()
        otra = _crear(client, auth_headers).json()
        r = client.post(
            f"/tarjetas/{una['id']}/imagen",
            json={
                "key": f"tarjetas/{otra['id']}/11111111-1111-1111-1111-111111111111.jpg"
            },
            headers=auth_headers,
        )
        assert r.status_code == 422

    def test_tampoco_una_key_de_otra_coleccion(self, client, auth_headers):
        tarjeta = _crear(client, auth_headers).json()
        r = client.post(
            f"/tarjetas/{tarjeta['id']}/imagen",
            json={
                "key": f"regalos/{tarjeta['id']}/11111111-1111-1111-1111-111111111111.jpg"
            },
            headers=auth_headers,
        )
        assert r.status_code == 422
