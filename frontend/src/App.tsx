import { BrowserRouter, Routes, Route, Navigate, useNavigate } from "react-router-dom";
import LoginScreen from "./screens/loginScreen";
import OverviewScreen from "./screens/OverviewScreen";
import TrendsInsightsScreen from "./screens/Trendsinsightsscreen";
import ProtectedRoute from "./routes/ProtectedRoute";
import AppLayout from "./routes/AppLayout";
import { isLoggedIn } from "./api/tokenstore";

// LoginScreen takes an onSuccess callback rather than knowing about routing
// itself — this thin wrapper is what actually navigates after a successful
// login, keeping LoginScreen reusable and routing-agnostic.
function LoginRoute() {
  const navigate = useNavigate();
  return (
    <LoginScreen onSuccess={() => navigate("/overview", { replace: true })} />
  );
}

// Handles "/" and any unmatched path — sends already-logged-in people
// straight to the Overview, everyone else to the login screen.
function RootRedirect() {
  return <Navigate to={isLoggedIn() ? "/overview" : "/login"} replace />;
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginRoute />} />

        <Route element={<ProtectedRoute />}>
          <Route element={<AppLayout />}>
            <Route path="/overview" element={<OverviewScreen />} />
            <Route path="/trends" element={<TrendsInsightsScreen />} />
          </Route>
        </Route>

        <Route path="*" element={<RootRedirect />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;