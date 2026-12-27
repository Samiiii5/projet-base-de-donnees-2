import { useQuery } from '@tanstack/react-query'
import { BookOpen, Building2, Copy, DatabaseBackup, FlaskConical, KeyRound, MonitorSmartphone, Pill, ScrollText, ShieldCheck, Tag, TriangleAlert, UserCog, UsersRound } from 'lucide-react'
import { Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { Cadre, Contenu } from '../../composants/Cadre'
import { Menu, MenuLigne } from '../../design-system/ui'
import { api } from '../../lib/api'
import Comptes, { CodesServices } from './Comptes'
import { Corrections, Doublons } from './Dossiers'
import Referentiels from './Referentiels'
import Signalements from './Signalements'
import { Journal, Sauvegardes, Sessions } from './Surveillance'

export default function Administration() {
  const naviguer = useNavigate()
  const { pathname } = useLocation()
  const signalements = useQuery({ queryKey: ['signalements'], queryFn: () => api.get('administration/signalements/'), refetchInterval: 15000 })
  const ouverts = (signalements.data || []).filter((s) => !['RESOLU', 'REJETE'].includes(s.statut)).length
  const ligne = (chemin, icone, libelle, props) => (
    <MenuLigne icone={icone} aria-current={pathname.endsWith(chemin) ? 'page' : undefined} onClick={() => naviguer(`/administration/${chemin}`)} {...props}>{libelle}</MenuLigne>
  )
  return (
    <Cadre menus={<>
      <Menu libelle="Erreurs et dossiers" icone={TriangleAlert} badge={ouverts} compact>
        {ligne('signalements', TriangleAlert, 'Signalements et corrections', { badge: ouverts })}
        {ligne('corriger', UserCog, 'Corriger un dossier')}
        {ligne('doublons', Copy, 'Fusionner les doublons')}
      </Menu>
      <Menu libelle="Comptes" icone={UsersRound} compact>
        {ligne('comptes', UsersRound, 'Utilisateurs')}
        {ligne('codes', KeyRound, 'Codes des services')}
        {ligne('sessions', MonitorSmartphone, 'Sessions actives')}
      </Menu>
      <Menu libelle="Référentiels" icone={BookOpen} compact>
        {ligne('referentiels/centres', Building2, 'Centres')}
        {ligne('referentiels/medicaments', Pill, 'Médicaments')}
        {ligne('referentiels/tarifs', Tag, 'Tarifs et couvertures')}
        {ligne('referentiels/examens', FlaskConical, "Types d'examens")}
      </Menu>
      <Menu libelle="Sécurité" icone={ShieldCheck} compact>
        {ligne('journal', ScrollText, "Journal d'audit")}
        {ligne('sauvegardes', DatabaseBackup, 'Sauvegardes')}
      </Menu>
    </>}>
      <Contenu>
        <Routes>
          <Route path="signalements" element={<Signalements requete={signalements} />} />
          <Route path="corriger" element={<Corrections />} />
          <Route path="doublons" element={<Doublons />} />
          <Route path="comptes" element={<Comptes />} />
          <Route path="codes" element={<CodesServices />} />
          <Route path="sessions" element={<Sessions />} />
          <Route path="referentiels/:nom" element={<Referentiels />} />
          <Route path="journal" element={<Journal />} />
          <Route path="sauvegardes" element={<Sauvegardes />} />
          <Route path="*" element={<Navigate to="/administration/signalements" replace />} />
        </Routes>
      </Contenu>
    </Cadre>
  )
}
