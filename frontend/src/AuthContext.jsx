// Who is logged in, shared by every page.
//
// The login token is kept in the browser (see api.js). On start, we ask the
// backend "who am I?" with it. If the token is old or was logged out
// elsewhere, the backend says 401 and we forget it.
//
// Use it in any component with:  const { user, logIn, ... } = useAuth();
//   user = null (logged out) or { id, name, email, store: { name, slug } | null }
//   ready = false until we know whether someone is logged in
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import * as api from "./api.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(!api.getToken()); // nothing to check without a token

  const refreshUser = useCallback(async () => {
    if (!api.getToken()) return;
    try {
      setUser(await api.getMe());
    } catch (error) {
      // 401 = the token no longer works. Anything else (backend down):
      // keep the token and try again next time.
      if (error.status === 401) {
        api.setToken(null);
        setUser(null);
      }
    } finally {
      setReady(true);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const finish = ({ token, user }) => {
    api.setToken(token);
    setUser(user);
    return user;
  };

  const signUp = async (name, email, password) => finish(await api.signup(name, email, password));
  const logIn = async (email, password) => finish(await api.login(email, password));
  const googleLogIn = async (credential) => finish(await api.googleLogin(credential));
  // A throwaway sandbox seller (components/DemoSeller.jsx)
  const startDemoSeller = async () => finish(await api.startDemoSeller());

  const logOut = async () => {
    try {
      await api.logout(); // so the token stops working on the server too
    } catch {
      // Even if that fails, forget it here.
    }
    api.setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{ user, ready, signUp, logIn, googleLogIn, startDemoSeller, logOut, refreshUser, setUser }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
