/**
 * Дэлгүүрийн хуудсаар browser руу илгээх орчуулга. Орчуулга HTML бүрийн дотор очдог. Админы орчуулга хамгийн
 * том хэсэг бөгөөд дэлгүүрт хэрэггүй тул хасна. `/admin`-ы layout бүх орчуулгыг өөрөө дамжуулна.
 */
export function shopMessages<T extends { admin: unknown }>(messages: T): Omit<T, "admin"> {
  const rest: Partial<T> = { ...messages };
  delete rest.admin;
  return rest as Omit<T, "admin">;
}
