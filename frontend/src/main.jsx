import '@fontsource-variable/plus-jakarta-sans'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import { FournisseurImpression } from './composants/Impression'
import './design-system/impression.css'
import './design-system/tokens.css'
import { FournisseurMessages } from './design-system/ui'
import { FournisseurSession } from './lib/session'

const cache = new QueryClient({
  defaultOptions: {
    queries: { retry: (n, e) => n < 2 && !(e.statut >= 400 && e.statut < 500), refetchOnWindowFocus: false, staleTime: 2000 },
  },
})

createRoot(document.getElementById('root')).render(
  <QueryClientProvider client={cache}>
    <BrowserRouter>
      <FournisseurSession>
        <FournisseurMessages>
          <FournisseurImpression>
            <App />
          </FournisseurImpression>
        </FournisseurMessages>
      </FournisseurSession>
    </BrowserRouter>
  </QueryClientProvider>,
)
