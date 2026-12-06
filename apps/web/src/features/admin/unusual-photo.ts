import { ApiError } from "@/lib/api/errors";

/** API зургийг баталгаажуулахыг асуусан уу? */
export const isUnusualPhoto = (error: unknown) => error instanceof ApiError && error.is("unusualPhoto");
