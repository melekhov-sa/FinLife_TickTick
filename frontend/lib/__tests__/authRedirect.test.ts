import { describe, expect, it } from "vitest";
import { isPublicPath, loginRedirectPath, safeFrom } from "@/lib/authRedirect";

describe("loginRedirectPath", () => {
  it("запоминает, откуда пришли", () => {
    expect(loginRedirectPath("/money?tab=ops")).toBe("/login?from=%2Fmoney%3Ftab%3Dops");
  });

  it("со страниц входа и выхода — просто на вход", () => {
    expect(loginRedirectPath("/login?from=%2Fplan")).toBe("/login");
    expect(loginRedirectPath("/logout")).toBe("/login");
  });
});

describe("safeFrom", () => {
  it("свой путь — туда и возвращаем", () => {
    expect(safeFrom("/plan")).toBe("/plan");
    expect(safeFrom("/money?tab=ops")).toBe("/money?tab=ops");
  });

  it("пусто, чужой сайт или страница входа — на главную", () => {
    for (const from of [null, "", "//evil.com", "https://evil.com", "evil", "/login", "/logout"]) {
      expect(safeFrom(from)).toBe("/dashboard");
    }
  });
});

describe("isPublicPath", () => {
  it("вход, выход, сброс и публичные списки — без входа", () => {
    for (const p of ["/login", "/logout", "/reset-password", "/share/abc"]) {
      expect(isPublicPath(p)).toBe(true);
    }
  });

  it("остальное — только со входом", () => {
    for (const p of ["/", "/dashboard", "/settings/devices", "/login-history", "/shared"]) {
      expect(isPublicPath(p)).toBe(false);
    }
  });
});
