import { Heading, Text } from "@medusajs/ui"
import LocalizedClientLink from "@modules/common/components/localized-client-link"
import { buttonVariants } from "@/components/ui/button"

const Hero = () => {
  return (
    <section className="relative w-full overflow-hidden border-b border-ui-border-base bg-gradient-to-b from-white to-gray-50">
      <div className="mx-auto flex max-w-5xl flex-col items-center justify-center gap-y-5 px-6 py-28 text-center">
        <span className="rounded-full border border-ui-border-base bg-white px-3 py-1 text-xs font-medium uppercase tracking-[0.2em] text-ui-fg-muted">
          Boutique en ligne
        </span>
        <Heading level="h1" className="text-5xl font-semibold tracking-tight text-ui-fg-base">
          Imane Shop
        </Heading>
        <Text className="max-w-xl text-lg text-ui-fg-subtle">
          Une sélection de produits de qualité, livrés avec soin.
        </Text>
        <LocalizedClientLink href="/store" className={buttonVariants({ size: "lg" }) + " mt-2"}>
          Découvrir la boutique
        </LocalizedClientLink>
      </div>
    </section>
  )
}

export default Hero
