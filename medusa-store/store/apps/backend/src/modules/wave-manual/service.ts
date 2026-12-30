import { AbstractPaymentProvider } from "@medusajs/framework/utils"
import { randomBytes } from "crypto"

type WaveManualOptions = {
  walletNumber?: string
  merchantName?: string
}

class WaveManualProviderService extends AbstractPaymentProvider<WaveManualOptions> {
  static identifier = "wave-manual"

  protected options_: WaveManualOptions

  constructor(container: any, options: WaveManualOptions) {
    super(container, options)
    this.options_ = options
  }

  async initiatePayment(input: any): Promise<any> {
    const reference = "WAVE-" + randomBytes(4).toString("hex").toUpperCase()
    return {
      id: reference,
      status: "pending",
      data: {
        reference,
        amount: input.amount,
        currency_code: input.currency_code,
        wave_number: this.options_.walletNumber,
        transaction_ref: null,
        verified: false,
      },
    }
  }

  async getPaymentStatus(input: any): Promise<any> {
    return { status: "authorized", data: { ...input.data, awaiting_wave_check: !input.data?.verified } }
  }

  async authorizePayment(input: any): Promise<any> {
    return { status: "authorized", data: { ...input.data, awaiting_wave_check: !input.data?.verified } }
  }

  async capturePayment(input: any): Promise<any> {
    return { data: { ...input.data, verified: true, captured: true } }
  }

  async refundPayment(input: any): Promise<any> {
    return { data: { ...input.data, refunded: true } }
  }

  async cancelPayment(input: any): Promise<any> {
    return { data: { ...input.data, canceled: true } }
  }

  async deletePayment(input: any): Promise<any> {
    return { data: input.data }
  }

  async retrievePayment(input: any): Promise<any> {
    return { data: input.data }
  }

  async updatePayment(input: any): Promise<any> {
    return { data: { ...input.data, ...(input.data || {}) } }
  }

  async getWebhookActionAndData(_data: any): Promise<any> {
    return { action: "not_supported" }
  }
}

export default WaveManualProviderService
