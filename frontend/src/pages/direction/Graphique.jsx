import { ChartLine, Table2 } from 'lucide-react'
import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, LabelList, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { BoutonIcone, Carte, cx, Tableau, Vide } from '../../design-system/ui'
import { nombre } from '../../lib/format'

const COULEURS = ['var(--color-serie-1)', 'var(--color-serie-2)', 'var(--color-serie-3)', 'var(--color-serie-4)']
const AXE = { tick: { fontSize: 12, fill: 'var(--color-encre-3)' }, axisLine: false, tickLine: false }
const compact = (v) => (v >= 10000 ? `${nombre(Math.round(v / 1000))} k` : nombre(v))
const valeur = (v, unite) => (v == null ? '-' : `${nombre(v)}${unite ? ` ${unite}` : ''}`)

function Bulle({ active, payload, label, series, unite, jour }) {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded-champ border border-trait bg-carte px-3.5 py-2.5 text-sm shadow-flottant">
      <p className="mb-1 font-semibold">{jour ? `Le ${label}` : payload[0].payload.libelle}</p>
      {series.map((s) => (
        <p key={s.cle} className="flex items-center gap-2 text-encre-2">
          <span className="size-2.5 rounded-full" style={{ background: s.couleur }} />{series.length > 1 && <span>{s.libelle}</span>}
          <b className="ml-auto pl-3 text-encre">{valeur(payload[0].payload[s.cle], unite)}</b>
        </p>
      ))}
    </div>
  )
}

/** `rangs` associe chaque centre à une couleur fixe : filtrer ne repeint jamais un centre. */
export default function Graphique({ g, rangs }) {
  const [table, setTable] = useState(false)
  const series = g.series.map((s, i) => ({ ...s, couleur: COULEURS[s.centre ? rangs[s.centre] ?? i : g.series.length > 1 ? i + 2 : 0] }))
  const vide = !g.donnees.some((d) => series.some((s) => d[s.cle]))
  const parJour = g.forme === 'courbe' && g.donnees.every((d) => /^\d+$/.test(d.libelle))
  const large = g.forme === 'courbe' && parJour
  const bulle = <Tooltip cursor={g.forme === 'courbe' ? { stroke: 'var(--color-trait-fort)' } : { fill: 'var(--color-creux)' }} content={<Bulle series={series} unite={g.unite} jour={parJour} />} isAnimationActive={false} />
  const barre = (s) => <Bar key={s.cle} dataKey={s.cle} name={s.libelle} fill={s.couleur} maxBarSize={22} radius={g.forme === 'barres' ? [0, 4, 4, 0] : [4, 4, 0, 0]} animationDuration={450} />

  return (
    <Carte as="figure" className={cx('p-5', large && 'xl:col-span-2')}>
      <figcaption className="mb-4 flex items-center gap-4">
        <h3 className="font-bold">{g.titre}</h3>
        {series.length > 1 && <ul className="ml-auto flex flex-wrap gap-x-4 gap-y-1 text-sm text-encre-2">{series.map((s) => <li key={s.cle} className="flex items-center gap-1.5"><span className="size-2.5 rounded-full" style={{ background: s.couleur }} />{s.libelle}</li>)}</ul>}
        <BoutonIcone icone={table ? ChartLine : Table2} libelle={table ? 'Voir le graphique' : 'Voir les chiffres'} onClick={() => setTable(!table)} className={cx('-my-2 -mr-2', series.length === 1 && 'ml-auto')} />
      </figcaption>
      {vide ? <Vide compact icone={ChartLine} titre="Aucune donnée sur la période" /> : table ? (
        <Tableau className="max-h-80 overflow-y-auto" colonnes={[parJour ? 'Jour' : '', ...series.map((s) => ({ titre: series.length > 1 ? s.libelle : 'Valeur', droite: true }))]}>
          {g.donnees.map((d) => <tr key={d.libelle}><td>{d.libelle}</td>{series.map((s) => <td key={s.cle} className="text-right font-semibold">{valeur(d[s.cle], g.unite)}</td>)}</tr>)}
        </Tableau>
      ) : g.forme === 'barres' ? (
        <ResponsiveContainer width="100%" height={Math.max(130, g.donnees.length * 38)}>
          <BarChart data={g.donnees} layout="vertical" margin={{ left: 0, right: 72, top: 0, bottom: 0 }}>
            <XAxis type="number" hide /><YAxis type="category" dataKey="libelle" width={178} {...AXE} tick={{ fontSize: 12.5, fill: 'var(--color-encre-2)' }} tickFormatter={(t) => (t.length > 27 ? `${t.slice(0, 26)}…` : t)} />
            {bulle}
            <Bar dataKey="valeur" fill={series[0].couleur} maxBarSize={20} radius={[0, 4, 4, 0]} animationDuration={450}>
              <LabelList dataKey="valeur" position="right" formatter={(v) => (g.unite === 'F' ? `${nombre(v)} F` : nombre(v))} style={{ fontSize: 12.5, fontWeight: 600, fill: 'var(--color-encre)' }} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      ) : (
        <ResponsiveContainer width="100%" height={250}>
          {g.forme === 'courbe' ? (
            <LineChart data={g.donnees} margin={{ left: 0, right: 12, top: 8, bottom: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--color-trait)" /><XAxis dataKey="libelle" {...AXE} minTickGap={16} /><YAxis {...AXE} width={44} allowDecimals={false} tickFormatter={compact} domain={g.unite === '/ 5' ? [0, 5] : [0, 'auto']} />
              {bulle}
              {series.map((s) => <Line key={s.cle} dataKey={s.cle} name={s.libelle} type="linear" stroke={s.couleur} strokeWidth={2} dot={g.donnees.length < 10 ? { r: 4, fill: s.couleur, stroke: '#fff', strokeWidth: 2 } : false} activeDot={{ r: 5, stroke: '#fff', strokeWidth: 2 }} animationDuration={450} />)}
            </LineChart>
          ) : (
            <BarChart data={g.donnees} margin={{ left: 0, right: 12, top: 8, bottom: 0 }} barGap={2}>
              <CartesianGrid vertical={false} stroke="var(--color-trait)" /><XAxis dataKey="libelle" {...AXE} interval={0} /><YAxis {...AXE} width={44} allowDecimals={false} tickFormatter={compact} />
              {bulle}{series.map(barre)}
            </BarChart>
          )}
        </ResponsiveContainer>
      )}
    </Carte>
  )
}
