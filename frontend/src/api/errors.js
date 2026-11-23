// Matches the contract's shared error shape: {"error":{"code":"...","message":"..."}}
export class ApiError extends Error {
  constructor(status, code, message) {
    super(message)
    this.status = status
    this.code = code
  }
}
