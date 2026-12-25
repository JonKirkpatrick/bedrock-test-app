import { getHealth, getIdentity } from "./api.js";

const status = document.querySelector("#backend-status");
const eyebrow = document.querySelector(".eyebrow");

try {
  const [health, identity] = await Promise.all([getHealth(), getIdentity()]);
  document.title = identity.name;
  if (eyebrow) {
    eyebrow.textContent = identity.name.toUpperCase();
  }
  status.textContent = "Local service: " + health.status;
} catch (error) {
  console.error(error);
  status.textContent = "The local service could not be reached.";
}
