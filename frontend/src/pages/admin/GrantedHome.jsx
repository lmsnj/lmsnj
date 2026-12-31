import HomeTop from '../../components/home/HomeTop'

// Beranda admin yang hanya punya sebagian fitur (guru di Mode Admin, atau admin yang dibatasi): sapaan, menu yang boleh dibuka, pengumuman.
export default function GrantedHome() {
  return <HomeTop />
}
