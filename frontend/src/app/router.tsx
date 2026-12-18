import { createBrowserRouter, ScrollRestoration } from 'react-router-dom';
import { AppShell } from './layout/AppShell';
import { HomePage } from './pages/HomePage';
import { ExplorePage } from './pages/ExplorePage';
import { AboutPage } from './pages/AboutPage';

export const router = createBrowserRouter([
  {
    path: '/',
    element: <><AppShell /><ScrollRestoration /></>,
    children: [
      { index: true, element: <HomePage /> },
      // 상세는 홈 위에 겹쳐 뜬다. 주소를 직접 열어도 지도와 목록이 함께 보인다.
      { path: 'places/:placeId', element: <HomePage /> },
      { path: 'rankings', element: <ExplorePage /> },
      { path: 'about', element: <AboutPage /> },
      { path: '*', element: <HomePage /> },
    ],
  },
]);
