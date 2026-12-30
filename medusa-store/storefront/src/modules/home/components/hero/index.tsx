import { Heading, Text } from "@medusajs/ui"
import LocalizedClientLink from "@modules/common/components/localized-client-link"
import { buttonVariants } from "@/components/ui/button"

const Hero = () => {
  return (
    <section className="relative w-full overflow-hidden border-b border-ui-border-base bg-gradient-to-br from-emerald-950 via-emerald-900 to-stone-900">
      <div className="mx-auto flex max-w-5xl flex-col items-center justify-center gap-y-5 px-4 py-20 sm:px-6 sm:py-32 text-center">
        <span className="rounded-full border border-white/20 bg-white/10 px-3 py-1 text-xs font-medium uppercase tracking-[0.2em] text-emerald-100">
          Boutique en ligne
        </span>
        <Heading level="h1" className="text-4xl leading-tight font-bold sm:text-5xl tracking-tight text-white">
          Imane Shop
        </Heading>
        <Text className="max-w-xl text-lg text-emerald-50/90">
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
