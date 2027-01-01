import React, { useState as state, useEffect as effect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Sparkles,
  Store,
  ShoppingBag,
  LayoutGrid,
  GalleryVerticalEnd,
  Package,
  SlidersHorizontal,
  Headphones,
  ArrowUpRight,
  Plus,
  ArrowRight,
  Truck,
  Scale,
  LogOut,
  Search,
  Check,
  Send,
  BookOpen,
  X,
  Trash,
  Users,
  ScrollText,
  Tags,
  RotateCcw,
  Menu,
  Box,
} from "lucide-react";
import "@fontsource-variable/manrope";
import { Product } from "./Product";
import "./style.css";
const money = (n) => n.toLocaleString("fr-FR") + " MAD",
  get = (e) => Object.fromEntries(new FormData(e.currentTarget)),
  spec = (p) =>
    Object.entries(p.specs)
      .map(
        ([k, v]) =>
          k +
          " " +
          v +
          (["RAM", "Stockage", "SSD"].includes(k)
            ? " Go"
            : k === "Poids"
              ? " kg"
              : ""),
      )
      .join(" · "),
  unique = (a) => [...new Set(a)];
const tabs = {
  client: [
    ["Accueil", LayoutGrid],
    ["Catalogue", Store],
    ["Comparateur", Scale],
    ["Assistant", Sparkles],
    ["Panier", ShoppingBag],
    ["Commandes", Package],
    ["Préférences", SlidersHorizontal],
  ],
  catalogue: [
    ["Produits", Box],
    ["Promotions", Tags],
  ],
  service: [
    ["Retours", RotateCcw],
    ["Livraisons", Truck],
    ["Documents", BookOpen],
    ["Comptes", Users],
    ["Journal", ScrollText],
  ],
};
function Logo() {
  return (
    <div className="logo">
      <span>
        <GalleryVerticalEnd size={21} />
      </span>
      ShopSense
    </div>
  );
}
function Quote({ q }) {
  return (
    <div className="quote">
      {q.lines.map((p) => (
        <div key={p.ref}>
          {p.qty} × {p.name} · {p.ref}
          <b>{money(p.qty * p.price)}</b>
        </div>
      ))}
      <div>
        Sous-total<b>{money(q.subtotal)}</b>
      </div>
      <div>
        Remise {q.code}
        <b>− {money(q.discount)}</b>
      </div>
      <div>
        Livraison {q.mode} · estimée le {q.eta}
        <b>{money(q.shipping)}</b>
      </div>
      <div className="total">
        Total simulé<b>{money(q.total)}</b>
      </div>
    </div>
  );
}
function Compare({ list, add, remove }) {
  let keys = unique(list.flatMap((p) => Object.keys(p.specs)));
  return (
    <div className="overflow">
      <table>
        <thead>
          <tr>
            <th>Comparaison</th>
            {list.map((p) => (
              <th key={p.ref}>
                {p.name}{" "}
                {remove && (
                  <button
                    className="icon"
                    aria-label="Retirer"
                    onClick={() => remove(p)}
                  >
                    <X />
                  </button>
                )}
                <small>
                  {p.ref} · {p.qty} en stock
                </small>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {[
            "Prix",
            ...keys,
            ...(list[0]?.strong ? ["Atouts", "Limites"] : []),
          ].map((k) => (
            <tr key={k}>
              <td>{k}</td>
              {list.map((p) => (
                <td key={p.ref}>
                  {k === "Prix"
                    ? money(p.price)
                    : k === "Atouts"
                      ? p.strong
                      : k === "Limites"
                        ? p.limit
                        : (p.specs[k] ?? "—") +
                          (p.specs[k] && ["RAM", "SSD", "Stockage"].includes(k)
                            ? " Go"
                            : k === "Poids" && p.specs[k]
                              ? " kg"
                              : "")}
                </td>
              ))}
            </tr>
          ))}
          <tr>
            <td></td>
            {list.map((p) => (
              <td key={p.ref}>
                <button disabled={!p.qty} onClick={() => add(p)}>
                  <Plus />
                  Panier
                </button>
              </td>
            ))}
          </tr>
        </tbody>
      </table>
    </div>
  );
}
async function api(path, method = "GET", data) {
  let file = data instanceof FormData;
  let res = await fetch("/api/" + path, {
    method,
    headers: {
      ...(sessionStorage.t
        ? { Authorization: "Bearer " + sessionStorage.t }
        : {}),
      ...(file ? {} : { "Content-Type": "application/json" }),
    },
    body: file ? data : JSON.stringify(data),
  });
  let r = await res.json();
  if (!res.ok) {
    if (res.status === 401 && sessionStorage.t) {
      sessionStorage.removeItem("t");
      location.reload();
    }
    throw Error(r.detail || "Requête refusée.");
  }
  return r;
}
function App() {
  const [d, set] = state(null),
    [page, tab] = state(""),
    [busy, wait] = state(false),
    [msg, notify] = state(""),
    [modal, show] = state(null),
    [filters, filter] = state({}),
    [chosen, select] = state([]),
    [drawer, open] = state(false),
    [thread, setThread] = state(""),
    [chats, history] = state([]),
    [input, type] = state(""),
    [email, who] = state("sara"),
    [q, total] = state(null),
    [code, coupon] = state(""),
    [mode, ship] = state("standard"),
    [pending, typing] = state(""),
    [done, finish] = state({}),
    timer = useRef();
  function toast(t) {
    clearTimeout(timer.current);
    notify(t);
    timer.current = setTimeout(() => notify(""), 4800);
  }
  function go(p) {
    tab(p);
    show(null);
    open(false);
    window.scrollTo(0, 0);
  }
  async function load() {
    const next = await api("home");
    set(next);
    if (!page) tab(tabs[next.user.role][0][0]);
  }
  async function run(f) {
    if (busy) return;
    wait(true);
    try {
      await f();
    } catch (e) {
      toast(e.message);
    } finally {
      wait(false);
      typing("");
    }
  }
  effect(() => {
    if (sessionStorage.t) run(load);
  }, []);
  const flash = (
    <>
      {busy && <div className="loading">Traitement en cours…</div>}
      {msg && (
        <div role="status" className="toast" onClick={() => notify("")}>
          {msg}
        </div>
      )}
    </>
  );
  if (!d)
    return (
      <div className="login">
        {flash}
        <section>
          <Logo />
          <h1>
            Le bon choix,
            <br />
            du premier clic
            <br />à la livraison<span>.</span>
          </h1>
          <p>
            Comparez vos appareils, demandez conseil et retrouvez toutes vos
            commandes au même endroit.
          </p>
          <div className="art">
            <Product item={{ ref: "PC-02", name: "Aster Air" }} />
            <Product item={{ ref: "AU-01", name: "Wave" }} />
          </div>
        </section>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            let a = get(e);
            run(async () => {
              sessionStorage.t = (await api("login", "POST", a)).token;
              await load();
            });
          }}
        >
          <div className="eyebrow">BOUTIQUE DE DÉMONSTRATION</div>
          <h2>Bienvenue</h2>
          <p>Choisissez un profil fictif pour commencer.</p>
          <div className="row">
            {["sara", "hamza", "leila", "catalogue", "service"].map((n) => (
              <button
                className={n === email ? "" : "light"}
                type="button"
                key={n}
                onClick={() => who(n)}
              >
                {n === "leila" ? "Leïla" : n[0].toUpperCase() + n.slice(1)}
              </button>
            ))}
          </div>
          <label>
            Adresse e-mail
            <input
              name="email"
              key={email}
              type="email"
              required
              defaultValue={email + "@shop.test"}
            />
          </label>
          <label>
            Mot de passe
            <input
              name="password"
              type="password"
              required
              defaultValue="DemoShop!27"
            />
          </label>
          <button disabled={busy}>
            Se connecter <ArrowRight />
          </button>
          <small>Paiement simulé uniquement · Aucun débit réel</small>
        </form>
      </div>
    );
  const { user: u, products: ps, orders: os = [], cart = [] } = d,
    admin = u.role === "catalogue",
    cats = unique(ps.map((p) => p.category)),
    brands = unique(ps.map((p) => p.brand)),
    find = (ref) => ps.find((p) => p.ref === ref),
    count = cart.reduce((v, l) => v + l.qty, 0),
    selected = chosen.map(find),
    prefs = u.prefs;
  function mutate(
    path,
    data,
    method = "POST",
    message = "Modification enregistrée",
  ) {
    run(async () => {
      let res = await api(path, method, data);
      show(null);
      total(null);
      await load();
      toast(res?.count ? res.count + " fragments indexés" : message);
    });
  }
  function add(p) {
    mutate(
      "cart/" + p.ref,
      { qty: (cart.find((l) => l.ref === p.ref)?.qty || 0) + 1 },
      "PUT",
      "Article ajouté au panier",
    );
  }
  function compare(p) {
    if (chosen.includes(p.ref)) select(chosen.filter((x) => x !== p.ref));
    else if (chosen.length < 3) select([...chosen, p.ref]);
    else toast("Sélection limitée à trois articles.");
  }
  function preview(data, path = "prepare") {
    run(async () => show({ action: await api(path, "POST", data) }));
  }
  function approve(a, yes) {
    run(async () => {
      let res = await api("confirm/" + a.id, yes ? "POST" : "DELETE");
      let t = yes
        ? (res.tools ? "MCP · enregistrer_operation · " : "") +
          res.id +
          " · " +
          res.status
        : "Opération abandonnée";
      finish({ ...done, [a.id]: t });
      toast(t);
      show(null);
      total(null);
      await load();
    });
  }
  function send(question) {
    if (!question.trim()) return;
    run(async () => {
      typing(question);
      type("");
      let a = await api("chat", "POST", { question, thread });
      setThread(a.thread);
      history([...chats, a]);
      await load();
      setTimeout(
        () =>
          document
            .querySelector(".exchange:last-child")
            ?.scrollIntoView({ behavior: "smooth", block: "start" }),
        70,
      );
    });
  }
  function card(p) {
    let active = chosen.includes(p.ref);
    return (
      <article key={p.ref}>
        <button className="visual" onClick={() => show({ p })}>
          <Product item={p} />
          <span className={p.qty ? "pill" : "pill red"}>
            {p.qty ? p.qty + " en stock" : "Rupture"}
          </span>
        </button>
        <div className="pad">
          <small>
            {p.category} ・ {p.ref}
          </small>
          <h3 onClick={() => show({ p })}>{p.name}</h3>
          <p>{spec(p)}</p>
          <div className="row">
            <strong>{money(p.price)}</strong>
            {admin ? (
              <button onClick={() => show({ edit: p })}>Modifier</button>
            ) : (
              <>
                <button
                  title="Comparer"
                  className={active ? "icon" : "icon light"}
                  onClick={() => compare(p)}
                >
                  {active ? <Check /> : <Scale />}
                </button>
                <button
                  title="Ajouter au panier"
                  disabled={!p.qty}
                  className="icon"
                  onClick={() => add(p)}
                >
                  <Plus />
                </button>
              </>
            )}
          </div>
        </div>
      </article>
    );
  }
  function order(o) {
    return (
      <div className="panel" key={o.id}>
        <div className="between">
          <h3>{o.id}</h3>
          <span className="pill">{o.status}</span>
          <strong>{money(o.total)}</strong>
        </div>
        <p>
          {o.lines
            .map((l) => l.qty + " × " + l.name + " (" + l.ref + ")")
            .join(" • ")}
        </p>
        <small>
          Validée le {o.created}{" "}
          {o.status !== "Annulée" &&
            " · " +
              o.mode +
              " · " +
              (o.delivered
                ? "Livrée le " + o.delivered
                : "Estimation au " + o.eta)}
        </small>
        {o.returns.map((x) => (
          <p key={x.id}>
            Retour {x.ref} · {x.status} · {x.reason}
          </p>
        ))}
        {o.status === "Validée" && (
          <button
            className="light mt"
            onClick={() => preview({ op: "annulation", oid: o.id })}
          >
            Annuler la commande
          </button>
        )}
        {o.status === "Livrée" &&
          (o.eligible ? (
            o.lines
              .filter((l) => !o.returns.some((x) => x.ref === l.ref))
              .map((l) => (
                <button
                  className="light mt"
                  key={l.ref}
                  onClick={() => show({ ret: l })}
                >
                  Retourner {l.ref}
                </button>
              ))
          ) : (
            <small>Délai de retour dépassé</small>
          ))}
      </div>
    );
  }
  function action(a, full = false) {
    return (
      <div key={a.id} className="proposal">
        <h3>
          {
            {
              création: "Commande simulée",
              annulation: "Annulation de " + a.oid,
              retour: "Retour de " + a.ref,
              produit: "Modification de " + a.ref,
            }[a.op]
          }
        </h3>
        {a.quote ? (
          <Quote q={a.quote} />
        ) : a.previous ? (
          <p>
            {a.name} · {money(a.previous.price)} → {money(a.price)} · Stock{" "}
            {a.previous.qty} → {a.qty}
          </p>
        ) : (
          <p>
            {a.oid} · {money(a.amount)} · {a.reason} {a.state}
          </p>
        )}
        {done[a.id] ? (
          <b>{done[a.id]}</b>
        ) : (
          <div className="row mt">
            <button
              disabled={busy}
              onClick={() => (full ? approve(a, true) : show({ action: a }))}
            >
              {full ? "Confirmer" : "Vérifier et confirmer"}
            </button>
            <button className="light" onClick={() => approve(a, false)}>
              Refuser
            </button>
          </div>
        )}
      </div>
    );
  }
  let results = ps.filter(
    (p) =>
      (!filters.cat || filters.cat === p.category) &&
      (!filters.brand || filters.brand === p.brand) &&
      (!filters.max || p.price <= +filters.max) &&
      (!filters.stock || p.qty) &&
      (p.name + p.ref + p.category + " " + spec(p))
        .toLowerCase()
        .includes((filters.q || "").toLowerCase()),
  );
  let recs = ps
    .filter((p) => p.qty && (!prefs.budget || p.price <= prefs.budget))
    .sort((a, b) => score(b) - score(a));
  function score(p) {
    return (
      (["PC-01", "AU-02", "SP-03"].includes(p.ref) ? 1 : 0) +
      (p.brand === prefs.brand ? 3 : 0) +
      (/programm|étude/i.test(prefs.usage) &&
      p.category === "Ordinateurs" &&
      p.specs.RAM >= 16
        ? 4
        : 0) +
      (/montage/i.test(prefs.usage) && p.specs.GPU === "dédié" ? 5 : 0)
    );
  }
  const edit = modal?.edit,
    detail = modal?.p,
    ret = modal?.ret,
    op = { op: "création", code, mode };
  function table(headers, list) {
    return (
      <div className="overflow">
        <table>
          <thead>
            <tr>
              {headers.map((x) => (
                <th key={x}>{x}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {list.map((row, i) => (
              <tr key={i}>
                {row.map((x, j) => (
                  <td key={j}>{x}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        {list.length === 0 && (
          <p className="pad">Aucune donnée pour le moment.</p>
        )}
      </div>
    );
  }
  return (
    <>
      {flash}
      <aside className={drawer ? "open" : ""}>
        <Logo />
        <div className="eyebrow">ESPACE {u.role.toUpperCase()}</div>
        {tabs[u.role].map(([p, I]) => (
          <button
            key={p}
            className={page === p ? "active" : ""}
            onClick={() => go(p)}
          >
            <I />
            {p}
            {p === "Panier" && count > 0 && <b>{count}</b>}
            {p === "Comparateur" && chosen.length > 0 && <b>{chosen.length}</b>}
          </button>
        ))}
        <div className="push" />
        <div className="profile">
          <span>{u.name[0]}</span>
          <div>
            <b>{u.name}</b>
            <small>{u.email}</small>
          </div>
        </div>
        <button
          onClick={() =>
            run(async () => {
              await api("logout", "POST");
              sessionStorage.removeItem("t");
              location.reload();
            })
          }
        >
          <LogOut />
          Déconnexion
        </button>
      </aside>
      <main onClick={() => drawer && open(false)}>
        <header>
          <button
            className="mobile icon light"
            aria-label="Menu"
            aria-expanded={drawer}
            onClick={(e) => {
              e.stopPropagation();
              open(!drawer);
            }}
          >
            <Menu />
          </button>
          <h2>{page}</h2>
          <div className="push" />
          <small>Mode démonstration</small>
          {u.role === "client" && (
            <button className="white" onClick={() => go("Panier")}>
              <ShoppingBag />
              Panier ({count})
            </button>
          )}
        </header>
        {page === "Accueil" && (
          <>
            <div className="hero">
              <div>
                <div className="eyebrow">VOTRE ESPACE SHOPSENSE</div>
                <h1>Bonjour, {u.name}.</h1>
                <p>Quel appareil vous conviendrait le mieux ?</p>
                <button onClick={() => go("Assistant")}>
                  <Sparkles />
                  Demander conseil <ArrowUpRight />
                </button>
              </div>
              <Product item={find("PC-01")} />
            </div>
            <div className="stats">
              {[
                [
                  Package,
                  "Commandes en cours",
                  os.filter((o) => ["Validée", "Expédiée"].includes(o.status))
                    .length,
                ],
                [
                  Truck,
                  "En livraison",
                  os.filter((o) => o.status === "Expédiée").length,
                ],
                [RotateCcw, "Retours", os.flatMap((o) => o.returns).length],
              ].map(([I, label, v]) => (
                <button key={label} onClick={() => go("Commandes")}>
                  <I />
                  {label}
                  <b>{v}</b>
                </button>
              ))}
            </div>
            <div className="between">
              <h2>Pour vous</h2>
              <button className="link" onClick={() => go("Catalogue")}>
                Tout le catalogue <ArrowRight />
              </button>
            </div>
            <div className="grid">{recs.slice(0, 3).map(card)}</div>
            {!recs.length && <p>Aucun article dans votre budget habituel.</p>}
            <h2 className="mt">Dernières commandes</h2>
            {os.slice(0, 2).map(order)}
          </>
        )}
        {["Catalogue", "Produits"].includes(page) && (
          <>
            <div className="row filters">
              <input
                aria-label="Recherche dans le catalogue"
                placeholder="Nom, référence, RAM, sans fil…"
                value={filters.q || ""}
                onChange={(e) => filter({ ...filters, q: e.target.value })}
              />
              {[
                ["cat", cats, "Catégories"],
                ["brand", brands, "Marques"],
              ].map(([k, arr, label]) => (
                <select
                  key={k}
                  aria-label={label}
                  value={filters[k] || ""}
                  onChange={(e) => filter({ ...filters, [k]: e.target.value })}
                >
                  <option value="">{label}</option>
                  {arr.map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              ))}
              <input
                type="number"
                min="0"
                aria-label="Budget maximum en MAD"
                placeholder="Budget MAD"
                value={filters.max || ""}
                onChange={(e) => filter({ ...filters, max: e.target.value })}
              />
              <label>
                <input
                  type="checkbox"
                  checked={!!filters.stock}
                  onChange={(e) =>
                    filter({ ...filters, stock: e.target.checked })
                  }
                />{" "}
                En stock
              </label>
            </div>
            <div className="between">
              <div className="row">
                <p aria-live="polite">
                  {results.length} article{results.length === 1 ? "" : "s"}
                </p>
                {Object.values(filters).some(Boolean) && (
                  <button className="link" onClick={() => filter({})}>
                    <RotateCcw /> Réinitialiser les filtres
                  </button>
                )}
              </div>
              {!!chosen.length && (
                <button onClick={() => go("Comparateur")}>
                  Comparer ({chosen.length})
                </button>
              )}
            </div>
            {!results.length && (
              <p className="panel">
                Aucun article ne correspond à ces filtres. Essayez une autre
                référence ou augmentez le budget.
              </p>
            )}
            <div className="grid">{results.map(card)}</div>
          </>
        )}
        {page === "Comparateur" && (
          <>
            <p>Sélectionnez jusqu’à trois modèles dans le catalogue.</p>
            {selected.length > 0 && (
              <Compare list={selected} remove={compare} add={add} />
            )}
            <button className="mt" onClick={() => go("Catalogue")}>
              Choisir mes produits
            </button>
          </>
        )}
        {page === "Commandes" && os.map(order)}
        {page === "Préférences" && (
          <form
            className="panel"
            onSubmit={(e) => {
              e.preventDefault();
              let a = get(e);
              mutate("preferences", { ...a, budget: +a.budget }, "PUT");
            }}
          >
            <h3>Personnaliser mes conseils</h3>
            <label>
              Usages
              <input
                name="usage"
                defaultValue={prefs.usage}
                placeholder="Programmation, montage…"
              />
            </label>
            <label>
              Marque favorite
              <select name="brand" defaultValue={prefs.brand}>
                <option value="">Toutes</option>
                {brands.map((b) => (
                  <option key={b}>{b}</option>
                ))}
              </select>
            </label>
            <label>
              Budget habituel en MAD (0 pour aucune limite)
              <input
                name="budget"
                type="number"
                min="0"
                defaultValue={prefs.budget || 0}
              />
            </label>
            <button>Enregistrer</button>
          </form>
        )}
        {page === "Panier" &&
          (!count ? (
            <>
              <p>Votre panier est vide.</p>
              <button onClick={() => go("Catalogue")}>Voir le catalogue</button>
            </>
          ) : (
            <div className="split">
              <div>
                {cart.map((l) => (
                  <div className="panel row" key={l.ref}>
                    <Product item={find(l.ref)} />
                    <div className="push">
                      <h3>{find(l.ref).name}</h3>
                      {money(find(l.ref).price)}
                    </div>
                    <input
                      aria-label="Quantité"
                      className="qty"
                      type="number"
                      min="1"
                      max="99"
                      value={l.qty}
                      onChange={(e) =>
                        mutate("cart/" + l.ref, { qty: +e.target.value }, "PUT")
                      }
                    />
                    <button
                      aria-label={"Retirer " + l.ref + " du panier"}
                      className="light icon"
                      onClick={() =>
                        mutate("cart/" + l.ref, undefined, "DELETE")
                      }
                    >
                      <Trash />
                    </button>
                  </div>
                ))}
              </div>
              <div className="panel">
                <h3>Votre livraison</h3>
                <label>
                  Code promo
                  <input
                    value={code}
                    placeholder="CAMPUS10"
                    onChange={(e) => {
                      coupon(e.target.value);
                      total(null);
                    }}
                  />
                </label>
                <label>
                  Mode
                  <select
                    value={mode}
                    onChange={(e) => {
                      ship(e.target.value);
                      total(null);
                    }}
                  >
                    <option value="standard">standard</option>
                    <option value="express">express</option>
                  </select>
                </label>
                <button
                  onClick={() =>
                    run(async () => total(await api("quote", "POST", op)))
                  }
                >
                  Calculer
                </button>
                {q && (
                  <>
                    <Quote q={q} />
                    <button onClick={() => preview(op)}>Commander</button>
                  </>
                )}
              </div>
            </div>
          ))}
        {page === "Assistant" && (
          <>
            <div className="row">
              <select
                className="push"
                aria-label="Historique des conversations"
                value={thread}
                onChange={(e) => {
                  let id = e.target.value;
                  run(async () => {
                    history(id ? await api("messages/" + id) : []);
                    setThread(id);
                  });
                }}
              >
                <option value="">Nouvelle conversation</option>
                {d.threads.map((t) => (
                  <option value={t.id} key={t.id}>
                    {t.title}
                  </option>
                ))}
              </select>
              <button
                className="light"
                onClick={() => {
                  setThread("");
                  history([]);
                  type("");
                }}
              >
                <Plus />
                Nouvelle
              </button>
            </div>
            {!chats.length && !pending && (
              <div className="welcome">
                <Sparkles />
                <h2>Comment puis-je vous aider ?</h2>
                <p>
                  Un conseil d’achat, une comparaison ou le suivi de votre
                  colis.
                </p>
                {[
                  "Je cherche un portable pour programmer, léger, à moins de 8 000 MAD, avec mon code CAMPUS10.",
                  "Quel est le délai pour retourner un article déjà ouvert ?",
                  "Où en est ma commande CMD-2045 ?",
                ].map((x) => (
                  <button key={x} onClick={() => send(x)}>
                    {x}
                    <ArrowUpRight />
                  </button>
                ))}
              </div>
            )}
            {chats.map((a, i) => (
              <section className="exchange" key={i}>
                <div className="bubble">{a.question}</div>
                <div className="assistant">
                  <h3>
                    <Sparkles /> ShopSense
                  </h3>
                  <p>{a.text}</p>
                  <div className="row">
                    {a.tools.map((t, j) => (
                      <small className="trace" key={j}>
                        {t.name} · {t.result}
                      </small>
                    ))}
                  </div>
                  {a.sources.map((p, j) => (
                    <details key={j}>
                      <summary>
                        {p.name} · {p.section}
                      </summary>
                      <p>{p.text}</p>
                      <small>
                        {p.category} · {p.updated} ·{" "}
                        {p.trusted ? "Corpus initial" : "Document importé"}
                      </small>
                    </details>
                  ))}
                  {!!a.products.length && (
                    <Compare list={a.products} add={add} />
                  )}
                  {a.orders?.map(order)}
                  {a.actions.map((x) => action(x))}
                </div>
              </section>
            ))}
            {pending && <div className="bubble">{pending}</div>}
            <form
              className="composer"
              onSubmit={(e) => {
                e.preventDefault();
                send(input);
              }}
            >
              <input
                value={input}
                maxLength={600}
                onChange={(e) => type(e.target.value)}
                aria-label="Votre question"
                placeholder="Décrivez votre besoin…"
              />
              <button disabled={busy} aria-label="Envoyer">
                <Send />
              </button>
            </form>
          </>
        )}
        {page === "Promotions" && (
          <>
            <form
              className="panel row"
              onSubmit={(e) => {
                e.preventDefault();
                let a = get(e);
                mutate("promos", { ...a, percent: +a.percent }, "PUT");
              }}
            >
              <input placeholder="Code" name="code" required />
              <input
                type="number"
                placeholder="Remise %"
                min="1"
                max="100"
                name="percent"
                required
              />
              <input type="date" name="until" required />
              <button>Créer ou modifier</button>
            </form>
            {table(
              ["Code", "Réduction", "Expiration"],
              d.promos.map((x) => [x.code, x.percent + " %", x.until]),
            )}
          </>
        )}
        {page === "Documents" && (
          <>
            <form
              className="panel"
              onSubmit={(e) => {
                e.preventDefault();
                mutate("documents", new FormData(e.target));
              }}
            >
              <h3>Enrichir le corpus</h3>
              <p>
                Fichier texte UTF-8 ou Markdown · 100 ko maximum · une section
                par titre
              </p>
              <div className="row">
                <input type="file" name="file" accept=".txt,.md" required />
                <input name="kind" placeholder="Type" defaultValue="Conseil" />
                <input
                  name="category"
                  defaultValue="Toutes"
                  placeholder="Catégorie"
                />
                <input name="ref" placeholder="Référence éventuelle" />
              </div>
              <div className="row mt">
                <button>Importer et indexer</button>
                <button
                  type="button"
                  className="light"
                  onClick={() => mutate("reindex")}
                >
                  Réindexer le corpus
                </button>
              </div>
            </form>
            {table(
              ["Fichier", "Type", "Catégorie", "Référence", "Mise à jour"],
              [...d.documents]
                .reverse()
                .map((x) => [x.name, x.kind, x.category, x.ref, x.updated]),
            )}
          </>
        )}
        {page === "Retours" &&
          table(
            ["Commande", "Article", "Motif", "État", "Décision"],
            d.returns.map((x) => [
              x.oid,
              x.ref,
              x.reason,
              x.state,
              x.status === "En attente" ? (
                <div className="row">
                  {["Accepté", "Refusé"].map((k) => (
                    <button
                      key={k}
                      onClick={() => mutate("returns/" + x.id + "/" + k)}
                    >
                      {k}
                    </button>
                  ))}
                </div>
              ) : (
                x.status
              ),
            ]),
          )}
        {page === "Livraisons" &&
          table(
            ["Commande", "Statut", "Étape suivante"],
            d.shipments.map((x) => [
              x.id,
              x.status,
              <button onClick={() => mutate("ship/" + x.id)}>
                {x.status === "Validée" ? "Expédier" : "Livrer"}
              </button>,
            ]),
          )}
        {page === "Comptes" &&
          table(
            ["Nom", "Compte", "Profil", "Accès"],
            d.users.map((x) => [
              x.name,
              x.email,
              x.role,
              x.id !== u.id ? (
                <button
                  className="light"
                  onClick={() => mutate("account/" + x.id)}
                >
                  {x.active ? "Suspendre" : "Activer"}
                </button>
              ) : (
                "Vous"
              ),
            ]),
          )}
        {page === "Journal" &&
          table(
            ["Date UTC", "Compte", "Opération", "Résultat"],
            d.logs.map((x) => [x.created, x.uid, x.tool, x.summary]),
          )}
      </main>
      {modal && (
        <div className="back" onClick={() => show(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <button className="icon light close" onClick={() => show(null)}>
              <X />
            </button>
            {detail && (
              <>
                <Product item={detail} />
                <h2>{detail.name}</h2>
                <p>
                  {detail.category} · {detail.ref} · {detail.qty} en stock
                </p>
                <p>{spec(detail)}</p>
                <h2>{money(detail.price)}</h2>
                {admin ? (
                  <button onClick={() => show({ edit: detail })}>
                    Modifier
                  </button>
                ) : (
                  <button disabled={!detail.qty} onClick={() => add(detail)}>
                    Ajouter au panier
                  </button>
                )}
              </>
            )}
            {modal.action && action(modal.action, true)}
            {ret && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  preview({
                    ...get(e),
                    op: "retour",
                    oid: ret.oid,
                    ref: ret.ref,
                  });
                }}
              >
                <h3>Retour de {ret.name}</h3>
                <label>
                  État
                  <select name="state">
                    <option>intact</option>
                    <option>ouvert complet</option>
                    <option>endommagé</option>
                  </select>
                </label>
                <label>
                  Motif
                  <input name="reason" required />
                </label>
                <button>Vérifier le retour</button>
              </form>
            )}
            {edit && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  let { name, price, qty, ...specs } = get(e);
                  for (let k in specs)
                    if (typeof edit.specs[k] === "number") specs[k] = +specs[k];
                  preview(
                    { ref: edit.ref, name, price: +price, qty: +qty, specs },
                    "product",
                  );
                }}
              >
                <h3>Modifier {edit.ref}</h3>
                {Object.entries({
                  name: edit.name,
                  price: edit.price,
                  qty: edit.qty,
                  ...edit.specs,
                }).map(([k, v]) => (
                  <label key={k}>
                    {{ name: "Nom", price: "Prix MAD", qty: "Stock" }[k] || k}
                    <input
                      required
                      name={k}
                      type={typeof v === "number" ? "number" : "text"}
                      step="any"
                      defaultValue={v}
                    />
                  </label>
                ))}
                <button>Vérifier</button>
              </form>
            )}
          </div>
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
