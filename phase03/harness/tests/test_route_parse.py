"""The route patterns of the code parser shared by the training-data builder (S02 derived inventory) and the registry
(scripts/build_training_data.py parse_interfaces; runbook Q31, 17 Nov). CPU only, no data.

    cd phase03 && PYTHONDONTWRITEBYTECODE=1 ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_route_parse -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import build_training_data as btd  # noqa: E402


def routes(text):
    return btd.parse_interfaces(text)[0]


class Routes(unittest.TestCase):
    def test_server_routes(self):
        self.assertEqual(routes("app.get('/api/notes', h)"), [("GET", "/api/notes")])
        self.assertEqual(routes('router.post("/threads/:id/reply", h)'), [("POST", "/threads/:id/reply")])
        self.assertEqual(routes("r.delete(`${BASE}/items/:id`, h)"), [("DELETE", "${BASE}/items/:id")])
        # a Python decorator is matched by two patterns (as built; S02 and the registry's counts take distinct routes)
        self.assertEqual(set(routes("@router.get('/learning/advice')")), {("GET", "/learning/advice")})
        self.assertEqual(routes("fastify.route({ method: 'PUT', url: '/x/:id' })"), [("PUT", "/x/:id")])

    def test_dict_lookups_are_not_routes(self):
        self.assertEqual(routes('why = r.get("why")'), [])
        self.assertEqual(routes("name = f.get('name', '')"), [])
        self.assertEqual(routes('api.get("http://localhost:5173/api")'), [])
        self.assertEqual(routes("config.get('/not/a/route')"), [])      # 'config' is not a router name

class LocalConstants(unittest.TestCase):
    """15 Dec: route files that build every path from a constant of their own function."""
    def test_function_local_base(self):
        text = ("export async function plugin(app) {\n  const base = \"/api/relate/files/:fileId/ai\";\n"
                "  app.get(base, session, h);\n  app.patch(`${base}/settings`, session, h);\n}\n"
                "function other(app) {\n  const base = \"/api/other\";\n  app.get(`${base}/runs/:id`, h);\n}\n")
        routes, _, _ = btd.parse_interfaces(text)
        self.assertEqual(sorted(routes), [("GET", "/api/other/runs/:id"), ("GET", "/api/relate/files/:fileId/ai"),
                                          ("PATCH", "/api/relate/files/:fileId/ai/settings")])

    def test_unresolved_stays_for_the_repository(self):
        routes, _, _ = btd.parse_interfaces("app.get(`${API_BASE}/x`, h);\napp.get(path, h);\n")
        self.assertEqual(routes, [("GET", "${API_BASE}/x")])          # a lower-case name without a constant: no route

    def test_definition_after_the_route_is_not_used(self):
        routes, _, _ = btd.parse_interfaces("app.get(`${base}/x`, h);\nconst base = \"/late\";\n")
        self.assertEqual(routes, [("GET", "${base}/x")])


class Normalise(unittest.TestCase):
    """Paths as written in code (Q31, 25 Nov): query strings, template parameters, template bases."""

    def test_unchanged(self):
        for p in ["/api/notes", "/x/:id/", "/", "description", "${await this.getUserEndpoint()}", "/items/{id}"]:
            self.assertEqual(btd.normalise_route(p), p)

    def test_parameters_and_queries(self):
        n = btd.normalise_route
        self.assertEqual(n("/opportunities/${id}/vacancy"), "/opportunities/:id/vacancy")
        self.assertEqual(n("/directives/${current.id}/versions"), "/directives/:id/versions")
        self.assertEqual(n("/admin/sources/${row.adapter_key}"), "/admin/sources/:adapter_key")
        self.assertEqual(n("/campaigns/${campaignId}/activity?${query}"), "/campaigns/:campaignId/activity")
        self.assertEqual(n("/opportunities?limit=200&sort=score${campaignId ? "), "/opportunities")
        self.assertEqual(n("/learning/patterns?outcome=${outcome}${refresh ? "), "/learning/patterns")
        self.assertEqual(n("/api/organizer/expenses${path}"), "/api/organizer/expenses")      # glued: the path ends
        self.assertEqual(n("/api/x/${a ? 'b' : 'c'}/y"), "/api/x")
        self.assertEqual(n("/f/${encodeURIComponent(name)}"), "/f/:name")
        self.assertEqual(n("/api/apps/v1/templates?app=docs"), "/api/apps/v1/templates")
        self.assertEqual(n("${TEMPLATES_BASE}/recent/:fileId"), "${TEMPLATES_BASE}/recent/:fileId")

    def test_constants(self):
        seen = {}
        from collections import defaultdict
        seen = defaultdict(set)
        btd.add_path_constants(seen, 'export const LIBRARY_BASE = "/api/apps/v1/diagram/library";\n'
                                     "const STOCK_BASE: string = '/api/apps/v1/stock/'\nlet x = '/not/upper'\n"
                                     "  const base = name.split('/')\nPY_BASE = \"/py\"\nDUP = '/a'\n")
        btd.add_path_constants(seen, "export const DUP = '/b'")
        c = btd.unique_constants(seen)
        self.assertEqual(c, {"LIBRARY_BASE": "/api/apps/v1/diagram/library", "STOCK_BASE": "/api/apps/v1/stock/",
                             "PY_BASE": "/py"})                                  # DUP is ambiguous

    def test_resolve(self):
        c = {"LIBRARY_BASE": "/api/apps/v1/diagram/library", "STOCK_BASE": "/api/apps/v1/stock/"}
        r = btd.resolve_route
        self.assertEqual(r("${LIBRARY_BASE}/templates", c), ("/api/apps/v1/diagram/library/templates", True))
        self.assertEqual(r("${STOCK_BASE}/:id", c), ("/api/apps/v1/stock/:id", True))
        self.assertEqual(r("${LIBRARY_BASE}", c), ("/api/apps/v1/diagram/library", True))
        self.assertEqual(r("${base}/v1.0/:email", c), ("${base}/v1.0/:email", False))   # computed at run time
        self.assertEqual(r("${UNKNOWN}", c), (None, False))                             # bare and unknown: no route
        self.assertEqual(r("/x/${id}", c), ("/x/:id", False))

    def test_parse_and_resolve(self):
        text = ("app.get(LIBRARY_BASE, session, h)\napp.get(`${LIBRARY_BASE}/:id`, h)\n"
                "app.post(NOPE, h)\napi.get(`/opportunities/${id}`)\napi.get(`/opportunities/${row.id}`)")
        routes = [(m, p, "f.ts") for m, p in btd.parse_interfaces(text)[0]]
        got = btd.resolve_routes(routes, {"LIBRARY_BASE": "/lib"})
        self.assertEqual(sorted(got), [("GET", "/lib", "f.ts"), ("GET", "/lib/:id", "f.ts"),
                                       ("GET", "/opportunities/:id", "f.ts")])


class Prefixes(unittest.TestCase):
    """FastAPI router prefixes, in the file and from include_router in another file (Q31, 25 Nov)."""

    def test_in_file_prefix(self):
        text = ('router = APIRouter(prefix="/meetings", tags=["m"])\n@router.get("/{id}")\n@router.post("/")\n'
                '@app.get("/health")\n')
        self.assertEqual(sorted(routes(text)), [("GET", "/health"), ("GET", "/meetings/{id}"), ("POST", "/meetings/")])

    def test_decorator_read_once(self):
        self.assertEqual(routes("@router.get('/learning/advice')"), [("GET", "/learning/advice")])
        self.assertEqual(routes("router = APIRouter()\n@router.get('/x')"), [("GET", "/x")])

    MAIN = ("from app.routers import meetings, tokens\nfrom app.routers.auth import router as auth_router\n"
            "from .health import router\nfrom app.routers import (\n    rooms,\n)\n"
            'app.include_router(meetings.router, prefix="/api")\napp.include_router(tokens.router, prefix=prefix)\n'
            "app.include_router(auth_router, prefix='/api', tags=['auth'])\napp.include_router(router)\n"
            'app.include_router(rooms.router, prefix="/api")\n')

    def test_mounts(self):
        self.assertEqual(btd.fastapi_mounts(self.MAIN), [("app.routers.meetings", "/api", None),
                                                         ("app.routers.tokens", None, None),
                                                         ("app.routers.auth", "/api", "auth_router"),
                                                         ("health", "", "router"), ("app.routers.rooms", "/api", None)])

    def test_mount_map(self):
        files = {"backend/app/routers/meetings.py", "backend/app/routers/tokens.py", "backend/app/routers/auth.py",
                 "backend/app/health.py", "other/meetings.py", "backend/app/routers/rooms.py"}
        mounts = btd.fastapi_mounts(self.MAIN) + [("app.routers.rooms", "/v2", None)]    # rooms: two prefixes
        self.assertEqual(btd.mount_map(mounts, files), {"backend/app/routers/meetings.py": "/api",
                                                        "backend/app/routers/auth.py": "/api"})
        got = btd.resolve_routes([("GET", "/meetings/{id}", "backend/app/routers/meetings.py"),
                                  ("GET", "/x", "backend/app/routers/tokens.py")], {}, btd.mount_map(mounts, files))
        self.assertEqual(got, [("GET", "/api/meetings/{id}", "backend/app/routers/meetings.py"),
                               ("GET", "/x", "backend/app/routers/tokens.py")])


    def test_package_reexport(self):
        init = "from .auth import router as auth_router\nfrom .users import (\n    router as users_router,\n)\n"
        rx = btd.package_reexports("backend/app/routers/__init__.py", init)
        self.assertEqual(rx, {("backend/app/routers", "auth_router"): "backend/app/routers/auth",
                              ("backend/app/routers", "users_router"): "backend/app/routers/users"})
        self.assertEqual(btd.package_reexports("backend/app/routers/x.py", init), {})
        main = "from .routers import (\n    auth_router,\n    users_router,\n)\napp.include_router(auth_router, prefix='/api')\n"
        files = {"backend/app/routers/auth.py", "backend/app/routers/users.py"}
        self.assertEqual(btd.mount_map(btd.fastapi_mounts(main), files, rx), {"backend/app/routers/auth.py": "/api"})


class Tables(unittest.TestCase):
    """CREATE TABLE names (Q89, 23 Nov): only a name followed by its column list."""

    def tables(self, text):
        return set(btd.parse_interfaces(text)[1])

    def test_statements(self):
        self.assertEqual(self.tables("CREATE TABLE users (id int)"), {"users"})
        self.assertEqual(self.tables("create table if not exists \"notes\" (\n id text)"), {"notes"})
        self.assertEqual(self.tables("CREATE TABLE IF NOT EXISTS\n  jobs(id int)"), {"jobs"})
        self.assertEqual(self.tables("CREATE TABLE public.items (id int)"), {"items"})

    def test_prose_is_not_a_table(self):
        self.assertEqual(self.tables("# CREATE TABLE IF NOT EXISTS does not add columns"), set())
        self.assertEqual(self.tables("-- we create table rows later"), set())


if __name__ == "__main__":
    unittest.main()
