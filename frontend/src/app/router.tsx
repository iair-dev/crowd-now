import { createBrowserRouter } from 'react-router-dom';
import { AppShell } from './layout/AppShell';
import { HomePage } from './pages/HomePage';
import { RankingsPage } from './pages/RankingsPage';
import { AboutPage } from './pages/AboutPage';

export const router = createBrowserRouter([
  {
    path: '/',
    element: <AppShell />,
    children: [
      { index: true, element: <HomePage /> },
      // 상세는 홈 위에 겹쳐 뜬다. 주소를 직접 열어도 지도와 목록이 함께 보인다.
      { path: 'places/:placeId', element: <HomePage /> },
      { path: 'rankings', element: <RankingsPage /> },
      { path: 'about', element: <AboutPage /> },
      { path: '*', element: <HomePage /> },
    ],
  },
]);
