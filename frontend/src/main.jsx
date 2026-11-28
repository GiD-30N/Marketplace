// Entry point: starts React and sets up page routing.
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App.jsx";
import { AuthProvider } from "./AuthContext.jsx";
import { BuyerLocationProvider } from "./BuyerLocation.jsx";
import { CartProvider } from "./CartContext.jsx";
import { StoresProvider } from "./StoresContext.jsx";
import "./styles.css";

// The "providers" share data with every page:
//   Auth          -> who is logged in
//   BuyerLocation -> where the buyer is (StoresProvider needs it for distances)
//   Stores        -> the ranked store list and favourites
//   Cart          -> what's in the cart
createRoot(document.getElementById("root")).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <BuyerLocationProvider>
          <StoresProvider>
            <CartProvider>
              <App />
            </CartProvider>
          </StoresProvider>
        </BuyerLocationProvider>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>
);
